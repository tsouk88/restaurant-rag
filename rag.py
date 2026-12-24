from langchain_google_genai import GoogleGenerativeAIEmbeddings , ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from pdf2image import convert_from_path
from langchain_core.messages import HumanMessage
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field
import base64
from io import BytesIO
from dotenv import load_dotenv
import os
import json
load_dotenv()

POPPLER_PATH = r"C:/Users/tsouk/Desktop/python-practice/Library/bin"


class Dish(BaseModel):
    name: str = Field(description="Το όνομα του πιάτου ή του ποτού")
    category: str = Field(description="Η κατηγορία του μενού στην οποία ανήκει, στα αγγλικά")
    ingredients: str = Field(description="Τα υλικά του πιάτου , Προσοχη οταν δεν υπαρχουν μενει κενο . επισης αν υπαρχει σημανση για αλλεργιες σημειωνεται εδω" , default="") 
    price: float | None = Field(description="Η αριθμητική τιμή, όπως ακριβώς αναγράφεται στο μενού , αν δεν υπάρχει τιμή το αφήνεις κενό" , default=None)
    currency: str = Field(description="Ο κωδικός ISO του νομίσματος του μενού, π.χ. EUR, USD, GBP")
    translation: str = Field(description="Ολη η γραμμη του πιατου μονο στα ελληνικα, με τη μορφη 'κατηγορια - πιατο (υλικα)', π.χ. 'Κυρίως πιάτα - Λαβράκι στον φούρνο'. Αν δεν υπαρχουν υλικα, χωρις παρενθεση. Δεν προσθετεις υλικα που ξερεις απο αλλου" , default="")


class Menu(BaseModel):
    dishes: list[Dish]


EXTRACTION_RULES = (
    "Επέστρεψε κάθε πιάτο ή ποτό του μενού ως ξεχωριστή εγγραφή, με όνομα, κατηγορία, υλικά και τιμή. "
    "Οι κατηγορίες να είναι πάντα στα αγγλικά. "
    "Στο translation γραφεις ολη τη γραμμη μονο στα ελληνικα, μαζι και την κατηγορια. "
    "Αν ένα προϊόν έχει παραλλαγές με διαφορετική τιμή, κάνε ξεχωριστή εγγραφή για την καθεμία "
    "και βάλε την παραλλαγή στο όνομα, π.χ. 'Espresso (double)'. "
    "Το νόμισμα βγαίνει από το σύμβολο του μενού και είναι το ίδιο για όλα τα προϊόντα· "
    "μην μετατρέψεις ποτέ τιμές, γράψε τον αριθμό όπως αναγράφεται. "
    "Μην επιστρέψεις επικεφαλίδες, ονόματα καταστημάτων ή σχόλια — μόνο προϊόντα με τιμή ή κενό αν η τιμή δεν αναγράφεται"
)


def dish_text(d: Dish) -> str:
    if not d.ingredients:
        return f"{d.category} - {d.name}"
    return f"{d.category} - {d.name} ({d.ingredients})"


def process_menu(pdf_path: str, collection_name: str):
    llm = ChatGoogleGenerativeAI(model="gemini-3.6-flash", google_api_key=os.getenv("GEMINI_KEY"))
    extractor = llm.with_structured_output(Menu)
    json_path = f"{collection_name}.json"
    embedding_model = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-001",
        google_api_key=os.getenv("GEMINI_KEY")
    )
    existing = Chroma(
        collection_name=collection_name,
        persist_directory="./chroma_db",
        embedding_function=embedding_model
    )
    count = existing._collection.count()
    print(f"Collection {collection_name} count: {count}")
    if count > 0:
        return existing

    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            dishes = [Dish(**d) for d in json.load(f)]
    elif pdf_path.endswith(".html"):
        print("HTML branch entered")
        with open(pdf_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")
        dishes = extractor.invoke(f"{EXTRACTION_RULES}\n\nΤο μενού:\n{soup.get_text()}").dishes
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump([d.model_dump() for d in dishes], f, ensure_ascii=False)
    else:
        images = convert_from_path(pdf_path, poppler_path=POPPLER_PATH)
        dishes = []
        failed = []
        for i, image in enumerate(images):
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            image_data = base64.b64encode(buffer.getvalue()).decode()
            message = HumanMessage(content=[
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}},
                {"type": "text", "text": EXTRACTION_RULES},
            ])
            try:
                dishes.extend(extractor.invoke([message]).dishes)
            except Exception as e:
                failed.append(i)
                print(f"Σελίδα {i} απέτυχε: {e}")
        if failed:
            raise RuntimeError(f"Απέτυχαν οι σελίδες {failed} — το μενού θα ήταν ελλιπές")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump([d.model_dump() for d in dishes], f, ensure_ascii=False)

    chunks = [
        Document(
            page_content=d.translation or dish_text(d),
            metadata={"category": d.category, "price": d.price, "ingredients": d.ingredients, "original": dish_text(d), "currency": d.currency}
        )
        for d in dishes
    ]
    print(f"Total chunks: {len(chunks)}")

    vectorstore = Chroma.from_documents(
        collection_name=collection_name,
        documents=chunks,
        embedding=embedding_model,
        persist_directory="./chroma_db"
    )
    return vectorstore


def extract_menu(pdf_path: str) -> dict:
    llm = ChatGoogleGenerativeAI(model="gemini-3.6-flash", google_api_key=os.getenv("GEMINI_KEY"))
    parser = StrOutputParser()
    chain=llm|parser
    if pdf_path.endswith(".html"):
            print("HTML branch entered")
            with open(pdf_path, "r", encoding="utf-8") as f:
                content = f.read()
            soup = BeautifulSoup(content, "html.parser")
            text = soup.get_text()
            example = "{'coffee': {'Espresso': {'single': 2.20}}}"
            prompt = f"""η μορφη που θα επιστρεψεις θα ειναι dictionary καθε κατηγορια ειναι ενα key, καθε προιον key μεσα στην κατηγορία και η τιμή του το value . ΠΡΟΣΟΧΗ καποια key θα είναι διπλά σε αυτήν την περύπτωση βάζουμε και άλλα key μεσα σε αυτα τα keys με values κανονικα. Ενα παράδειγμα ειναι {example} Επέστρεψε μόνο το JSON, χωρίς κανένα άλλο κείμενο,Χωρίς markdown, χωρίς ```json blocks, μόνο raw JSON
            το αρχειο που θα επεξεργατεις ειναι το {text}"""
            response = chain.invoke(prompt)
            return response
    else:
            images = convert_from_path(pdf_path, poppler_path=POPPLER_PATH)
            full_menu = {}
            for i in range(len(images)):
                buffer = BytesIO()
                images[i].save(buffer, format="PNG")
                image_data = base64.b64encode(buffer.getvalue()).decode()
                message = HumanMessage(content=[
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{image_data}"}
                },
                {
                    "type": "text",
                    "text": "η μορφη που θα επιστρεψεις θα ειναι dictionary καθε κατηγορια ειναι ενα key, καθε προιον key μεσα στην κατηγορία και η τιμή του το value . ΠΡΟΣΟΧΗ καποια key θα είναι διπλά σε αυτήν την περύπτωση βάζουμε και άλλα key μεσα σε αυτα τα keys με values κανονικα. Ενα παράδειγμα ειναι { 'coffee': { 'Espresso': { 'single': 2.20, 'double': 3.30, 'lungo': 2.20 }, 'Americano': 3.00 } }Επέστρεψε μόνο το JSON, χωρίς κανένα άλλο κείμενο,Χωρίς markdown, χωρίς ```json blocks, μόνο raw JSON"
                }

            ])
            response = chain.invoke([message])
            try:
                data = json.loads(str(response))
                full_menu.update(data)
            except:
                print(f"Page {i} skipped")
    return full_menu
