import os
import traceback
from contextlib import asynccontextmanager
from typing import Optional, List

from fastapi import FastAPI, Request, HTTPException, Depends, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from dotenv import load_dotenv
import jwt

from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq
from langchain_chroma import Chroma

from toarim_embedder import TóarimEmbedder
from orchestrator import get_compiled_graph
from orchestrator.tools import generate_administrative_pdf


# ==============================================================================
# 1. Pydantic Schemas (Strict Data Validation)
# ==============================================================================

class ChatRequest(BaseModel):
    session_id: str
    message: str
    user_role: Optional[str] = None

class ChatResponse(BaseModel):
    response_text: str
    error: bool

# ==============================================================================
# 2. Lifespan Management (The Pre-Warmer)
# ==============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Initializes heavy dependencies exactly ONCE during startup.
    Adheres strictly to the Lifespan Management rule in the Constitution.
    """
    print("Initializing EnvironmentalAsesor Pre-Warmer...")
    
    # 1. Load Environment Variables
    load_dotenv()
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379")
    
    # 2. Initialize LLM Engine
    print("Instantiating ChatGroq (llama-3.1-8b-instant)...")
    llm = ChatGroq(model="llama-3.1-8b-instant")
    
    # 3. Initialize Embedder (Strict Local Import)
    print("Instantiating TóarimEmbedder...")
    embedder = TóarimEmbedder()
    
    # 4. Initialize Vector Store (Locality Principle)
    print("Pre-warming Chroma Vector Store with Local Embedder...")
    vector_store = Chroma(persist_directory="./chroma_db", embedding_function=embedder)
        
    # 5. Compile Graph
    print(f"Compiling Orchestrator Graph with Redis Saver at {redis_url}...")
    compiled_graph = get_compiled_graph(redis_url=redis_url)
    
    # 6. Attach to App State
    app.state.llm = llm
    app.state.embedder = embedder
    app.state.vector_store = vector_store
    app.state.compiled_graph = compiled_graph
    
    print("Pre-Warmer complete. System is ready.")
    
    yield
    
    # 7. Teardown
    print("Shutting down... Clearing dependencies.")
    app.state.llm = None
    app.state.embedder = None
    app.state.vector_store = None
    app.state.compiled_graph = None

# ==============================================================================
# 3. FastAPI Initialization
# ==============================================================================

app = FastAPI(title="EnvironmentalAsesor API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict to React Native/Admin Dashboard domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==============================================================================
# 4. Security & JWT Configuration
# ==============================================================================

security_scheme = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)):
    """
    Validates the incoming JWT bearer token to secure the endpoint.
    """
    token = credentials.credentials
    secret_key = os.environ.get("JWT_SECRET_KEY", "test-secret-key-do-not-use-in-prod")
    algorithm = os.environ.get("JWT_ALGORITHM", "HS256")
    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        user: str = payload.get("sub")
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ==============================================================================
# 5. API Routes
# ==============================================================================

@app.post("/v1/chat", response_model=ChatResponse)
async def chat_endpoint(request: Request, body: ChatRequest, current_user: str = Depends(get_current_user)):
    """
    Primary interaction endpoint handling reasoning, RAG, and execution.
    """
    try:
        # Extract globally initialized dependencies from state
        llm = request.app.state.llm
        embedder = request.app.state.embedder
        vector_store = request.app.state.vector_store
        compiled_graph = request.app.state.compiled_graph
        
        if not compiled_graph or not llm or not vector_store:
            raise RuntimeError("Dependencies not fully initialized in lifespan.")

        # Construct configuration for LangGraph (passing DB session and initialized LLM)
        config = {
            "configurable": {
                "thread_id": body.session_id,
                "llm": llm,
                "embedder": embedder,
                "vector_store": vector_store
            }
        }
        
        # Invoke LangGraph asynchronous state machine
        input_state = {"messages": [HumanMessage(content=body.message)]}
        output_state = await compiled_graph.ainvoke(input_state, config=config)
        
        # Extract results
        messages = output_state.get("messages", [])
        last_message = messages[-1].content if messages else "No response generated."
        error_flag = output_state.get("error_flag", False)
        
        # External Trigger: PDF Generation Hook
        # As per tools-execution.spec.md, invoke the standalone utility if the intent was DRAFT_MEMO
        document_draft_content = output_state.get("document_draft", "")
        if output_state.get("user_intent") == "DRAFT_MEMO" and document_draft_content and not error_flag:
            try:
                # Generate PDF and extract download URL
                pdf_url = await generate_administrative_pdf(
                    markdown_content=document_draft_content,
                    document_type="MEMO",
                    target_audience=body.user_role
                )
                
                # Append the generated secure URL to the final synthesized AI message
                last_message += f"\n\n**Document Ready for Download:** {pdf_url}"
            except Exception as pdf_error:
                print(f"PDF Generation Failed: {pdf_error}")
                last_message += "\n\n*(Note: The document draft was created, but the PDF conversion engine is currently unavailable.)*"
                
        return ChatResponse(
            response_text=last_message,
            error=error_flag
        )
        
    except Exception as e:
        print(f"CRITICAL API ERROR: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Internal Orchestration Error")


# ==============================================================================
# 6. Knowledge Base Management Routes
# ==============================================================================

class KnowledgeUploadResponse(BaseModel):
    filename: str
    chunks_stored: int
    total_documents: int
    status: str

class KnowledgeStatusResponse(BaseModel):
    total_documents: int
    collection_name: str


@app.get("/v1/knowledge/status", response_model=KnowledgeStatusResponse)
async def knowledge_status(request: Request):
    """Returns the current status of the knowledge base (number of documents indexed)."""
    try:
        vector_store = request.app.state.vector_store
        if not vector_store:
            raise RuntimeError("Vector store not initialized.")
        
        collection = vector_store._collection
        count = collection.count()
        return KnowledgeStatusResponse(
            total_documents=count,
            collection_name=collection.name
        )
    except Exception as e:
        print(f"Knowledge status error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/knowledge/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge_document(
    request: Request,
    file: UploadFile = File(...),
    current_user: str = Depends(get_current_user)
):
    """
    Accepts a PDF file, extracts text, chunks it, and stores embeddings
    in ChromaDB to build the local knowledge base (Locality Principle).
    """
    import fitz  # PyMuPDF

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    try:
        vector_store = request.app.state.vector_store
        if not vector_store:
            raise RuntimeError("Vector store not initialized.")

        # 1. Read PDF content
        pdf_bytes = await file.read()
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")

        # 2. Extract text from all pages
        full_text = ""
        for page in doc:
            full_text += page.get_text()
        doc.close()

        if not full_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract text from the PDF.")

        # 3. Intelligent chunking respecting paragraph/sentence boundaries (spec §3.1)
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=150,
            separators=["\n\n", "\n", ". ", " "]
        )
        chunks = splitter.split_text(full_text)

        # 4. Store chunks into ChromaDB with metadata
        from langchain_core.documents import Document
        documents = [
            Document(
                page_content=chunk,
                metadata={
                    "source": file.filename,
                    "chunk_index": idx,
                    "total_chunks": len(chunks)
                }
            )
            for idx, chunk in enumerate(chunks)
        ]

        vector_store.add_documents(documents)

        # 5. Get updated count
        collection = vector_store._collection
        total_count = collection.count()

        return KnowledgeUploadResponse(
            filename=file.filename,
            chunks_stored=len(chunks),
            total_documents=total_count,
            status="success"
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Knowledge upload error: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")
