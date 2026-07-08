# Restaurant Menu RAG

![Chat demo screenshot](docs/screenshot.png)

A RAG-based chat assistant that answers questions about restaurant menus — grounded strictly in the actual menu content, not general knowledge. Built to support multiple restaurants at once, each with its own isolated menu data.

**[▶️ Watch demo video](docs/demo.mp4)**

## How it works

Each restaurant's menu (ingested from PDF or HTML) is embedded and stored in its own ChromaDB collection. When a user asks a question, the system:

1. Fans out the query across every restaurant's collection in parallel (LangGraph `Send` API)
2. Retrieves the most relevant menu chunks per restaurant
3. Passes all retrieved context to the LLM with an explicit instruction: answer only from the menus provided, and say so if the answer isn't there
4. Returns which restaurant(s) have the item and at what price

This fan-out pattern means adding a new restaurant is just adding a new collection — no changes to the retrieval or reasoning logic.

```
User question
     │
     ▼
 get_menus (list all restaurant collections)
     │
     ▼  (fan-out: one branch per restaurant)
 search_menu × N  →  results (LLM grounds answer in retrieved context only)
```

## Features

- **Multi-restaurant retrieval**: one chat interface, many independent menu knowledge bases
- **Grounded answers**: the LLM is explicitly instructed not to use general knowledge — if it's not in the menu, it says so, rather than guessing
- **JWT-authenticated admin login**: separate access for restaurant owners/admins vs. public chat users
- **Rate limiting** on the API to prevent abuse
- **Conversation memory** via LangGraph checkpointing, so follow-up questions keep context

## Tech stack

- **Backend:** FastAPI, LangGraph (fan-out via `Send` API), LangChain
- **Vector store:** ChromaDB (one collection per restaurant)
- **LLM / Embeddings:** Gemini 2.5 Flash, Gemini embeddings
- **Auth:** JWT
- **Frontend:** Next.js (`restaurant-rag/`)

## Project structure

```
main.py              FastAPI app, routes, rate limiting
agent.py             LangGraph fan-out RAG pipeline
auth.py              JWT authentication
rag.py               PDF/HTML ingestion + ChromaDB indexing
restaurant-rag/       Next.js frontend
data/                Raw menu files (PDF/HTML) — not committed
uploads/             User-uploaded menus — not committed
chroma_db/           Vector store — not committed, regenerated from data/
```

## Running locally

```bash
# backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn main:app --reload

# frontend
cd restaurant-rag
npm install
npm run dev
```

Requires a `.env` file (not committed) with `GEMINI_KEY` and any auth-related secrets.

## Status

Core RAG pipeline, multi-restaurant fan-out, and JWT admin auth are complete and working — see the demo above. Currently runs locally; public deployment is planned next.
