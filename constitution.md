# System Constitution: The Anti-Gravity Engine

## 1. Core Paradigm (Spec-Driven Development)
This project strictly follows the Spec-Driven Development (SDD) methodology. 
- **Rule 0:** Code is a derived artifact. The single source of truth is the `.spec.md` files.
- **Rule 1:** Manual editing of generated source code is strictly forbidden unless addressing an emergency hotfix. All logical changes must be made in the spec files and regenerated.
- **Rule 2:** The AI must strictly follow the architectural patterns defined in this constitution. If a spec contradicts the constitution, the constitution wins.

## 2. Technology Stack
- **Backend:** Python 3.10+, FastAPI, Uvicorn.
- **LLMOps / Orchestration:** LangChain, LangGraph.
- **Inference:** Groq API (`llama-3.1-8b-instant` / `mixtral`).
- **Embeddings:** `TóarimEmbedder` (Local execution).
- **Vector Store:** ChromaDB (Local).
- **Caching & State:** Redis.
- **Frontend:** React Native (Cross-platform).

## 3. Backend & API Rules (Strict Enforcement)
Based on the foundational engine design, all FastAPI services must adhere to the following:
- **Lifespan Management:** All external connections, LLM initializations, Embedders, and Database clients MUST be initialized asynchronously using `@asynccontextmanager` at the FastAPI lifespan level.
- **State Injection:** Initialized clients must be attached to `app.state` (e.g., `app.state.model`, `app.state.vectorstore`). Route handlers must retrieve instances from `request.app.state`.
- **Validation:** Every single endpoint MUST use strict Pydantic `BaseModel` classes for both Requests and Responses. No raw JSON parsing.
- **Chain Construction:** All LLM operations must use LangChain Expression Language (LCEL) using the pipe operator (`|`).
- **Async First:** All route handlers and LangChain invocations must be `async` and use `await` (e.g., `ainvoke`, `astream`).

## 4. LangGraph & Orchestration Rules
- **Cyclical State:** LangGraph must be used for any logic requiring tool execution, routing, or multi-step decision-making. 
- **State Persistence:** Graph state must be persistable via Redis checkpoints to allow users to pause and resume workflows.
- **The Locality Principle:** The system must always attempt to answer queries using local semantic caching (Redis) or local embeddings (`TóarimEmbedder` + ChromaDB) before firing off an external API call to Groq.

## 5. Domain & Business Constraints
- **Absolute Privacy:** No internal institutional data, federal HR regulations, or employee data may be sent to external embedding models. All RAG context generation must happen locally.
- **Output Sanitization:** Any generated PDF document (Memos, Administrative Acts) must pass through a strict Pydantic output parser to guarantee formatting compliance before being compiled by the document engine.
- **Affiliate Transparency:** The `Education_Match_Tool` must append a clear, standardized disclaimer to any generated marketplace links indicating they are sponsored educational recommendations.