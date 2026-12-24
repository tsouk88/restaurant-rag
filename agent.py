from typing import TypedDict,Annotated
import os
from langchain.chat_models import init_chat_model
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver 
from langgraph.types import Send
from dotenv import load_dotenv
from operator import add
from langchain_core.messages import HumanMessage, AIMessage , BaseMessage

load_dotenv()

class State(TypedDict):
    question: str
    menus: list[str]
    results: Annotated[list[str], add]
    final_answer: str
    current_menu: str
    messages: Annotated[list[BaseMessage], add]

llm = init_chat_model(
    model="google_genai:gemini-3.5-flash-lite",
    api_key=os.getenv("GEMINI_KEY"),
    temperature=0.7,
    max_retries=10
)
embedding_model = GoogleGenerativeAIEmbeddings(
     model="models/gemini-embedding-001", 
    google_api_key=os.getenv("GEMINI_KEY")
)
checkpointer = InMemorySaver()

async def getMenus(state:State):
    import chromadb
    client = chromadb.PersistentClient(path="./chroma_db")
    collections = client.list_collections()
    menus = [c.name for c in collections if c.name != "langchain" and c.count() > 0]
    return {"menus": menus}

def price_text(doc):
    if not doc.metadata.get('price'):
        return f"{doc.metadata.get('original') or doc.page_content} — Price not listed"
    else:
        return f"{doc.metadata.get('original') or doc.page_content} — {doc.metadata.get('price')} {doc.metadata.get('currency', 'EUR')}"

async def search_menu(state:State):
    results_vectorstore = Chroma(
        collection_name=state["current_menu"],
        persist_directory="./chroma_db",
        embedding_function=embedding_model
        )
    results = results_vectorstore.similarity_search(state["question"], k=8)
    context = "\n".join([
        price_text(doc)
        for doc in results
    ])
    clean_name = state['current_menu'].replace('.html', '').replace('.pdf', '')
    return {"results": state["results"] + [f"Restaurant: {clean_name}\n{context}"]}

async def results(state:State):
    prompt = f"""You are a waiter. Answer ONLY based on the restaurant menus provided below.
                Do NOT use general knowledge. If the answer is not in the menus, say so.
                User asked: {state["question"]}
                Menu results: {state["results"]}
                Tell the user WHICH restaurant has the option and what it costs."""
    messages=state["messages"] + [HumanMessage(content=prompt)]
    response = await llm.ainvoke(messages)
    return {
        "final_answer": response.content,
        "messages": [HumanMessage(content=state["question"]), AIMessage(content=response.content)]
    }
    

graph = StateGraph(State)

graph.add_node("get_menus", getMenus)
graph.add_node("search_menu", search_menu)
graph.add_node("results", results)

graph.add_edge(START, "get_menus")
def fan_out(state: State):
    return [Send("search_menu", {**state, "current_menu": menu}) for menu in state["menus"]]

graph.add_conditional_edges("get_menus", fan_out)
graph.add_edge("search_menu", "results")
graph.add_edge("results", END)
app = graph.compile(checkpointer=checkpointer)

    