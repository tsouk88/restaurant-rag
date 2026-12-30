from langchain_chroma import Chroma
import chromadb
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os
from dotenv import load_dotenv
from mcp.server import MCPServer
from mcp.types import ToolAnnotations

host=os.getenv("MCP_HOST", "127.0.0.1")
mcp=MCPServer("menus")
client=chromadb.PersistentClient(path="./chroma_db")
MAX_DISTANCE=0.63
MAX_DISHES=20

load_dotenv()
embedding_model = GoogleGenerativeAIEmbeddings(
     model="models/gemini-embedding-001", 
    google_api_key=os.getenv("GEMINI_KEY")
)


def pick_menus(area: str | None = None , type=None):
    g=[]
    for r in client.list_collections():
        if not r.metadata:
            continue 
        if (not area or area == r.metadata["area"]) and (not type or type in r.metadata["type"].split(",")) :
            g.append(r)
    return g


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def search_menus (question: str, area: str | None = None, type: str | None = None)-> list[dict]:
    """Search restaurant menus in Chios and return matching dishes with prices.
    Use it when a guest asks where to eat, or for a dish, a type of food or a restaurant.

    Args:
        question: What the guest is looking for, always in Greek, e.g. "ψάρι" or "χορτοφαγικά πιάτα".
        area: Leave empty if the guest did not name an area .Area of the restaurants, lowercase without accents: "χωρα", "λαγκαδα", "μεστα".
        type: Optional kind of restaurant, lowercase without accents: "ταβερνα",
              "ψαροταβερνα", "σουβλακι", "ψητα", "παστα", "πιτσα". Leave empty if the
              guest did not ask for a kind.
    """
    menus=pick_menus(area , type)
    picked=[]
    question_vector= embedding_model.embed_query(question)
    for m in menus:
        results_vectorstore = Chroma(
            collection_name=m.name,
            persist_directory="./chroma_db",
            embedding_function=embedding_model
            )
        results = results_vectorstore.similarity_search_by_vector_with_relevance_scores(question_vector, k=8)
        for r,s in results:
            dish=(r.metadata.get("original") or r.page_content).split(" - ", 1)[1]
            d={"restaurant":m.metadata["name"] ,"category": r.metadata["category"] , "dish":dish , "price":r.metadata.get("price") , "area":  m.metadata["area"] , "score": s}
            picked.append(d)
    keep=sorted(picked, key=lambda d: d["score"])
    kept=[]
    for k in keep:
        if k["score"]<MAX_DISTANCE:
            kept.append(k)
    return kept[:MAX_DISHES]

if __name__=="__main__":
    import asyncio
#tools = asyncio.run(mcp.list_tools())
#print(tools[0])
    mcp.run(transport="streamable-http", port=8100 , host=host)