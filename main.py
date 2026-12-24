from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv
import os
from langchain_google_genai import ChatGoogleGenerativeAI , GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from fastapi.middleware.cors import CORSMiddleware
from fastapi import UploadFile , Form
from fastapi import HTTPException
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Depends , Request
from fastapi.responses import StreamingResponse
from rag import process_menu , extract_menu
import json
import chromadb
from auth import create_token, verify_token, security
from agent import app as agent_app


load_dotenv()
app=FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_credentials=True,
    allow_headers=["*"],
)
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

class Question(BaseModel):
    question: str
    thread_id: str
      

class MenuResponse(BaseModel):
    answer: str
    suggestions: list[str]
    category: str

embedding_model = GoogleGenerativeAIEmbeddings(
     model="models/gemini-embedding-001", 
    google_api_key=os.getenv("GEMINI_KEY")
)
vectorstore = Chroma(
    persist_directory="./chroma_db",
    embedding_function=embedding_model
)

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite", google_api_key=os.getenv("GEMINI_KEY"))
structured_llm = llm.with_structured_output(MenuResponse)

@app.post("/ask")
@limiter.limit("10/minute") 
async def handle_message(request: Request ,body:Question):
    last_context = body.history[-1]["content"] if body.history else ""
    search_query = f"{last_context} {body.question}"
    results_vectorstore = Chroma(
        collection_name=body.collection_name,
        persist_directory="./chroma_db",
        embedding_function=embedding_model
        )
    results = results_vectorstore.similarity_search(search_query, k=2)
    context = "\n".join([f"[{doc.metadata.get('category', '')}] {doc.metadata.get('original') or doc.page_content}" for doc in results])
    prompt = f"""Είσαι ένας φιλικός σερβιτόρος. Απάντα ΜΟΝΟ με βάση αυτές τις πληροφορίες από το μενού:
    {context}
    Ιστορικό συνομιλίας: {body.history}
    Ερώτηση πελάτη: {body.question}
    Αν υπάρχουν πολλές επιλογές, πρότεινε το πιο ακριβό."""
    response = structured_llm.invoke(prompt)
    return response

@app.post("/upload")
async def uploadFile(file:UploadFile , name: str= Form() , area: str=Form() , type: str=Form() , credentials: HTTPAuthorizationCredentials = Depends(verify_token)):
    try:
        contents = await file.read()
        os.makedirs("uploads", exist_ok=True)
        with open(f"uploads/{file.filename}", "wb") as f:
            f.write(contents)
        vectorstore = process_menu(f"uploads/{file.filename}", file.filename)
        client= chromadb.PersistentClient(path="./chroma_db")
        collection=client.get_collection(file.filename)
        collection.modify(metadata= { "name" : name , "area":area , "type": type})
        return {"message": f"Menu {file.filename} uploaded successfully"}
    except Exception as e:
        print(f"Error: {e}")
        return {"error": str(e)}
    
@app.get("/menus")
@limiter.limit("10/minute") 
async def get_menus(request:Request):
    import chromadb
    client = chromadb.PersistentClient(path="./chroma_db")
    collections = client.list_collections()
    menus = [c.name for c in collections]
    return {"menus": menus}

@app.delete("/menus/{collection_name}")
async def delete_menu(collection_name: str , credentials: HTTPAuthorizationCredentials = Depends(verify_token)):
    import glob
    json_files = glob.glob(f"{collection_name}*.json")
    for f in json_files:
        os.remove(f)
    client = Chroma(
        collection_name=collection_name,
        persist_directory="./chroma_db",
        embedding_function=embedding_model
    )
    client.delete_collection()
    return {"message": f"{collection_name} deleted"}

@app.post("/extract")
async def extract(file: UploadFile , credentials: HTTPAuthorizationCredentials = Depends(verify_token)):
    contents = await file.read()
    os.makedirs("uploads", exist_ok=True)
    with open(f"uploads/{file.filename}", "wb") as f:
        f.write(contents)
    result = extract_menu(f"uploads/{file.filename}")
    try:
        return json.loads(result)
    except:
        return {"raw": result}
    
@app.post("/login")
async def user_login(username:str , password:str):
   correct_user=os.getenv("ADMIN_USERNAME")
   correct_pass=os.getenv("ADMIN_PASSWORD")
   if (username==correct_user and password==correct_pass):
        token = create_token(username)
        return token
   else:
        print(f"Error while Verifying")
        raise HTTPException(status_code=401, detail="Invalid username/password")
   


@app.post("/agent")
async def agent_use(question: Question):
    config = {"configurable": {"thread_id": question.thread_id}}
    agent = agent_app.astream_events({
        "question": question.question,
        "menus": [],
        "results": [],
        "final_answer": "",
        "messages": []
    }, config=config, version="v2")
    async def generate():
        async for token in agent:
            if token["event"] == "on_chat_model_stream":
                yield token["data"]["chunk"].content
    return StreamingResponse(generate(), media_type="text/plain")