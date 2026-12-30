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

## MCP server

`menu_mcp.py` exposes the menus over streamable HTTP, as three MCP tools. My [guest reply assistant for holiday rentals](https://github.com/tsouk88/short-stay-guest-helper) uses them.

- `search_menus(question, area, type)`, read-only: returns dishes with restaurant, area and price, not a written answer, so the calling agent decides what to say. The question is embedded once, not once per restaurant.
- `list_restaurants(area)`, read-only: the restaurants that have a menu, and whether it is only a part of it.
- `add_dishes(restaurant, area, type, dishes)`, **writes**: adds dishes to a restaurant, or creates it, marked as partial. A dish that is already there only gets the new price. Names with no Greek letters are translated in one call, so a search in Greek can find them.

**There is no login on the MCP server, and one of its tools writes.** The JWT login protects only the FastAPI app. Keep the server on localhost or on a private Docker network.

- The restaurant's name, area and type are filled in when the menu is uploaded, and stored in the metadata of its collection. The tool filters by them before it searches. A collection without them is skipped.
- `Dockerfile.mcp` builds an image with only the MCP server, without the FastAPI app.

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
menu_mcp.py          MCP server: search menus, list restaurants, add dishes
Dockerfile.mcp       image for the MCP server only
restaurant-rag/       Next.js frontend
data/                Raw menu files (PDF/HTML) — not committed
uploads/             User-uploaded menus — not committed
chroma_db/           Vector store — not committed. Dishes added over MCP are not in data/, so keep a backup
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

# MCP server, on http://127.0.0.1:8100/mcp
python menu_mcp.py
```

Do not run two copies of the MCP server on the same `chroma_db` folder, for example one in Docker and one outside.

Requires a `.env` file (not committed) with `GEMINI_KEY`, `SECRET_KEY`, `ADMIN_USERNAME` and `ADMIN_PASSWORD`. PDF menus also need [Poppler](https://poppler.freedesktop.org/): set `POPPLER_PATH` in `rag.py` to its `bin` folder.

To load a menu, open http://localhost:3000, log in as admin, fill in the restaurant's name, area and type, and upload the PDF.

## Status

Core RAG pipeline, multi-restaurant fan-out, and JWT admin auth are complete and working — see the demo above. Currently runs locally; public deployment is planned next.
