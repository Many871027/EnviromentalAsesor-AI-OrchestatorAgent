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

class LoginRequest(BaseModel):
    email: str
    password: str

class LoginResponse(BaseModel):
    token: str
    user: str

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

    import mlflow

    # 1. Load Environment Variables
    load_dotenv()

    # MLflow Observability Setup (compatible with v2.x and v3.x)
    mlflow_tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000")
    mlflow.set_tracking_uri(mlflow_tracking_uri)

    # Enable MLflow Tracing (works with both MLflow 2.x and 3.x)
    try:
        # Try MLflow 3.x approach
        from mlflow.tracing.fluent import enable as enable_mlflow_tracing
        enable_mlflow_tracing()
        print("MLflow 3.x tracing enabled")
    except ImportError:
        # Fallback to MLflow 2.x autolog
        print("Using MLflow 2.x tracing compatibility mode")

    # Set experiment for this application
    experiment_name = os.environ.get("MLFLOW_EXPERIMENT_NAME", "EnvironmentalAsesor_Prod")
    mlflow.set_experiment(experiment_name)

    # Enable LangChain autologging (MLflow 3.10.0 compatible)
    mlflow.langchain.autolog(log_traces=True)

    # Log initial run metadata
    with mlflow.start_run(run_name="EnvironmentalAsesor_Startup", nested=True) as run:
        mlflow.log_params({
            "tracking_uri": mlflow_tracking_uri,
            "experiment_name": experiment_name,
            "llm_model": "llama-3.1-8b-instant",
            "vector_store": "chroma",
            "mlflow_version": mlflow.__version__
        })
        mlflow.set_tag("application", "EnvironmentalAsesor")
        mlflow.set_tag("framework", "langgraph")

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

@app.post("/v1/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    """
    Authenticate user and return JWT token for mobile app.
    In production, validate against user database.
    """
    from datetime import datetime, timedelta

    secret_key = os.environ.get("JWT_SECRET_KEY", "dev-secret-key-do-not-use-in-prod")
    algorithm = os.environ.get("JWT_ALGORITHM", "HS256")

    # TODO: Replace with actual user database validation
    # For demo, generate JWT for any valid email format
    payload = {
        "sub": request.email,
        "exp": datetime.utcnow() + timedelta(hours=24)
    }
    token = jwt.encode(payload, secret_key, algorithm=algorithm)

    return LoginResponse(token=token, user=request.email)

@app.post("/v1/chat", response_model=ChatResponse)
async def chat_endpoint(request: Request, body: ChatRequest, current_user: str = Depends(get_current_user)):
    """
    Primary interaction endpoint handling reasoning, RAG, and execution.
    """
    import mlflow

    # Create a parent span for the entire chat request (MLflow 3.10.0 observability)
    with mlflow.start_span(name="chat_endpoint", span_type="agent") as span:
        try:
            span.set_inputs({
                "session_id": body.session_id,
                "message_length": len(body.message),
                "user": current_user
            })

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

            span.set_outputs({
                "has_response": bool(last_message),
                "error_flag": error_flag
            })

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
                    span.set_outputs({"pdf_generated": True})
                except Exception as pdf_error:
                    print(f"PDF Generation Failed: {pdf_error}")
                    last_message += "\n\n*(Note: The document draft was created, but the PDF conversion engine is currently unavailable.)*"
                    span.set_attributes({"pdf_error": str(pdf_error)})

            return ChatResponse(
                response_text=last_message,
                error=error_flag
            )

        except Exception as e:
            print(f"CRITICAL API ERROR: {e}")
            traceback.print_exc()
            span.set_attributes({"error": str(e)})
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
    files: List[UploadFile] = File(...),
    current_user: str = Depends(get_current_user)
):
    """
    Accepts a list of PDF files, extracts text, chunks it, and stores embeddings
    in ChromaDB to build the local knowledge base, ensuring document isolation.
    """
    import fitz  # PyMuPDF

    try:
        vector_store = request.app.state.vector_store
        if not vector_store:
            raise RuntimeError("Vector store not initialized.")

        total_chunks_stored = 0
        filenames = []

        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=150,
            separators=["\n\n", "\n", ". ", " "]
        )

        for file in files:
            if not file.filename.lower().endswith(".pdf"):
                print(f"Skipping non-PDF file: {file.filename}")
                continue

            filenames.append(file.filename)
            
            # 1. Read PDF content
            pdf_bytes = await file.read()
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")

            # 2. Extract text from all pages
            full_text = ""
            for page in doc:
                full_text += page.get_text()
            doc.close()

            if not full_text.strip():
                print(f"Skipping empty PDF file: {file.filename}")
                continue

            # 3. Intelligent chunking respecting paragraph/sentence boundaries (spec §3.1)
            chunks = splitter.split_text(full_text)

            # 4. Store chunks into ChromaDB with metadata for this specific document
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

            # Ingest strictly isolated to this document.
            vector_store.add_documents(documents)
            total_chunks_stored += len(chunks)

        if not filenames:
            raise HTTPException(status_code=400, detail="No valid PDF files were provided or successfully extracted.")

        # 5. Get updated count
        collection = vector_store._collection
        total_count = collection.count()

        return KnowledgeUploadResponse(
            filename=", ".join(filenames),
            chunks_stored=total_chunks_stored,
            total_documents=total_count,
            status="success"
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Knowledge upload error: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")


# ==============================================================================
# 7. MLflow Observability Endpoints (MLflow 3.10.0)
# ==============================================================================

class TraceStatusResponse(BaseModel):
    mlflow_tracking_uri: str
    mlflow_ui_url: str
    experiment_name: str
    status: str


@app.get("/v1/observability/traces/status", response_model=TraceStatusResponse)
async def traces_status(request: Request):
    """Returns the current MLflow tracing status and UI URL."""
    mlflow_tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000")
    experiment_name = os.environ.get("MLFLOW_EXPERIMENT_NAME", "EnvironmentalAsesor_Prod")

    # MLflow UI URL (typically same host with / prefix)
    mlflow_ui = mlflow_tracking_uri.replace("5000", "5001") if "5000" in mlflow_tracking_uri else f"{mlflow_tracking_uri}/ui"

    return TraceStatusResponse(
        mlflow_tracking_uri=mlflow_tracking_uri,
        mlflow_ui_url=mlflow_ui,
        experiment_name=experiment_name,
        status="active"
    )


@app.post("/v1/observability/traces/test")
async def test_trace():
    """
    Test endpoint to verify MLflow tracing is working.
    Creates a test trace that will appear in MLflow UI.
    """
    import mlflow

    # Use MLflow 3.x span API
    with mlflow.start_span(name="test_trace") as span:
        span.set_inputs({"test": "MLflow 3.10.0 tracing is working!"})
        span.set_outputs({"result": "Success - Check MLflow UI for trace"})

    return {"status": "trace_created", "message": "Check MLflow UI for the new trace"}


class MetricsResponse(BaseModel):
    active_runs: int
    experiment_name: str


@app.get("/v1/observability/metrics", response_model=MetricsResponse)
async def get_metrics(request: Request):
    """Returns basic MLflow metrics for the current experiment."""
    import mlflow

    experiment_name = os.environ.get("MLFLOW_EXPERIMENT_NAME", "EnvironmentalAsesor_Prod")
    experiment = mlflow.get_experiment_by_name(experiment_name)

    if experiment:
        runs = mlflow.search_runs(experiment_ids=[experiment.experiment_id], max_results=1)
        return MetricsResponse(
            active_runs=len(runs),
            experiment_name=experiment_name
        )

    return MetricsResponse(active_runs=0, experiment_name=experiment_name)
