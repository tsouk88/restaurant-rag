from langchain_google_genai import GoogleGenerativeAIEmbeddings , ChatGoogleGenerativeAI
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from pdf2image import convert_from_path
from langchain_core.messages import HumanMessage
from bs4 import BeautifulSoup
import base64
from io import BytesIO
from dotenv import load_dotenv
import os
import json
load_dotenv()

def process_menu(pdf_path: str, collection_name: str):
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=os.getenv("GEMINI_KEY"))
    parser = StrOutputParser()
    chain=llm|parser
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
    if pdf_path.endswith(".html"):
            print("HTML branch entered")
            with open(pdf_path, "r", encoding="utf-8") as f:
                content = f.read()
            soup = BeautifulSoup(content, "html.parser")
            text = soup.get_text()
            example = "{'coffee': {'Espresso': {'single': 2.20}}}"
            prompt = f"""η μορφη που θα επιστρεψεις θα ειναι dictionary καθε κατηγορια ειναι ενα key, καθε προιον key μεσα στην κατηγορία και η τιμή του το value . ΠΡΟΣΟΧΗ καποια key θα είναι διπλά σε αυτήν την περύπτωση βάζουμε και άλλα key μεσα σε αυτα τα keys με values κανονικα. Ενα παράδειγμα ειναι {example} Επέστρεψε μόνο το JSON, χωρίς κανένα άλλο κείμενο,Χωρίς markdown, χωρίς ```json blocks, μόνο raw JSON
            το αρχειο που θα επεξεργατεις ειναι το {text}"""  
            response = chain.invoke(prompt)
            full_menu = {}
            try:
                    data = json.loads(str(response))
                    full_menu.update(data)
            except:
                    print("HTML parsing failed")
    else:
        if not os.path.exists(json_path):
            images = convert_from_path(
                pdf_path,
                poppler_path=r"C:/Users/tsouk/Downloads/Release-26.02.0-0/poppler-26.02.0/Library/bin"
            )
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
                    "text": "η μορφη που θα επιστρεψεις θα ειναι dictionary καθε κατηγορια ειναι ενα key, καθε προιον key μεσα στην κατηγορία και η τιμή του το value . ΠΡΟΣΟΧΗ καποια key θα είναι διπλά σε αυτήν την περύπτωση βάζουμε και άλλα key μεσα σε αυτα τα keys με values κανονικα. Ενα παράδειγμα ειναι { 'coffee': { 'Espresso': { 'single': 2.20, 'double': 3.30, 'lungo': 2.20 }, 'Americano': 3.00 } }Επέστρεψε μόνο το JSON, χωρίς κανένα άλλο κείμενο,Χωρίς markdown, χωρίς ```json blocks, μόνο raw JSON"
                }
                
            ])  
                response = chain.invoke([message])
                try:
                    data = json.loads(str(response))
                    full_menu.update(data)
                except:
                    print(f"Page {i} skipped")
            full_menu.pop("AGORA RESIDENCE", None)
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(full_menu, f, ensure_ascii=False)
        else:
            with open(json_path, "r", encoding="utf-8") as f:
                full_menu = json.load(f)
    chunks = []
    for category, items in full_menu.items():
            chunks.append(Document(
            page_content=str(items),
            metadata={"category": category}
            ))
    print(f"Total chunks: {len(chunks)}")

    vectorstore = Chroma.from_documents(
                                collection_name=collection_name,
                                documents=chunks,
                                embedding=embedding_model,
                                persist_directory="./chroma_db"
                            )
    return vectorstore


def extract_menu(pdf_path: str) -> dict:
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=os.getenv("GEMINI_KEY"))
    parser = StrOutputParser()
    chain=llm|parser
    if pdf_path.endswith(".html"):
            print("HTML branch entered")
            with open(pdf_path, "r", encoding="utf-8") as f:
                content = f.read()
            soup = BeautifulSoup(content, "html.parser")
            text = soup.get_text()
            example = "{'coffee': {'Espresso': {'single': 2.20}}}"
            prompt = f"""η μορφη που θα επιστρεψεις θα ειναι dictionary καθε κατηγορια ειναι ενα key, καθε προιον key μεσα στην κατηγορία και η τιμή του το value . ΠΡΟΣΟΧΗ καποια key θα είναι διπλά σε αυτήν την περύπτωση βάζουμε και άλλα key μεσα σε αυτα τα keys με values κανονικα. Ενα παράδειγμα ειναι {example} Επέστρεψε μόνο το JSON, χωρίς κανένα άλλο κείμενο,Χωρίς markdown, χωρίς ```json blocks, μόνο raw JSON
            το αρχειο που θα επεξεργατεις ειναι το {text}"""  
            response = chain.invoke(prompt)
            return response
    else:
            images = convert_from_path(
                pdf_path,
                poppler_path=r"C:/Users/tsouk/Downloads/Release-26.02.0-0/poppler-26.02.0/Library/bin"
            )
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
                    "text": "η μορφη που θα επιστρεψεις θα ειναι dictionary καθε κατηγορια ειναι ενα key, καθε προιον key μεσα στην κατηγορία και η τιμή του το value . ΠΡΟΣΟΧΗ καποια key θα είναι διπλά σε αυτήν την περύπτωση βάζουμε και άλλα key μεσα σε αυτα τα keys με values κανονικα. Ενα παράδειγμα ειναι { 'coffee': { 'Espresso': { 'single': 2.20, 'double': 3.30, 'lungo': 2.20 }, 'Americano': 3.00 } }Επέστρεψε μόνο το JSON, χωρίς κανένα άλλο κείμενο,Χωρίς markdown, χωρίς ```json blocks, μόνο raw JSON"
                }
                
            ])  
            response = chain.invoke([message])
            try:
                data = json.loads(str(response))
                full_menu.update(data)
            except:
                print(f"Page {i} skipped")
    return full_menu