import os

import chromadb
import yaml
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

COLLECTION = "pasas.pdf"
K = 8

embedding_model = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001",
    google_api_key=os.getenv("GEMINI_KEY"),
)

store = Chroma(
    collection_name=COLLECTION,
    persist_directory="./chroma_db",
    embedding_function=embedding_model,
)

with open("eval_questions.yaml", encoding="utf-8") as f:
    questions = yaml.safe_load(f)

total_expected = 0
total_found = 0

for q in questions:
    query = q["query"]
    expected = q["expect"]

    hits = store.similarity_search_with_score(query, k=K)
    returned = [doc.metadata.get("original") or doc.page_content for doc, _ in hits]
    print(returned)
    scores = [score for _, score in hits]

    if not expected:
        print(f"{query:22} [ΚΕΝΟ] κοντινότερο={min(scores):.3f}  {returned[0]}")
        continue

    found = [e for e in expected if any(e in r for r in returned)]
    missed = [e for e in expected if e not in found]

    total_expected += len(expected)
    total_found += len(found)

    print(f"{query:22} {len(found)}/{len(expected)}   κοντινότερο={min(scores):.3f}")
    for m in missed:
        print(f"{'':22}   ΛΕΙΠΕΙ: {m}")

print()
print(f"recall@{K} = {total_found}/{total_expected} = {total_found / total_expected:.3f}")
