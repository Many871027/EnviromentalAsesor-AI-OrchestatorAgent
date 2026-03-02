import os
import pytest
import jwt
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch
from importlib import import_module
import sys

# Ensure the root app directory is available to Pytest inside the Docker container
# The Dockerfile sets WORKDIR to /app, so we add it explicitly to the path
sys.path.insert(0, '/app')

# Override env vars before importing main module
os.environ["JWT_SECRET_KEY"] = "test-secret-key-do-not-use-in-prod"
os.environ["JWT_ALGORITHM"] = "HS256"
# Mock out the heavy components from the lifespan since the actual API runner mounts them
from main import app, lifespan

# JWT Test Helper
def create_test_token(secret: str = "test-secret-key-do-not-use-in-prod", sub: str = "test_user") -> str:
    return jwt.encode({"sub": sub}, secret, algorithm="HS256")

@pytest.fixture
def valid_token():
    return create_test_token()

@pytest.fixture
def invalid_token():
    return create_test_token(secret="wrong-secret-key")

# ==============================================================================
# 1. Authentication Tests
# ==============================================================================

@pytest.mark.asyncio
async def test_1_unauthenticated_access():
    """Test 1: Unauthenticated Access. Assert 401 Unauthorized response."""
    # We bypass lifespan here using ASGITransport simply to test the route dependencies
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/v1/chat", json={
            "session_id": "test_session",
            "message": "Hello"
        })
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"

@pytest.mark.asyncio
async def test_2_invalid_jwt_signature(invalid_token):
    """Test 2: Invalid JWT Signature. Assert 401 response."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        headers = {"Authorization": f"Bearer {invalid_token}"}
        response = await ac.post("/v1/chat", json={
            "session_id": "test_session",
            "message": "Hello"
        }, headers=headers)
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token"

# ==============================================================================
# 3. Authorized Execution Tests (Mocking LLM & Graph)
# ==============================================================================

@pytest.mark.asyncio
async def test_3_authorized_access_mocked_llm(valid_token):
    """Test 3: Authorized Access with Mocked LLM. Assert 200 OK without burning credits."""
    
    # Mock the state attached to the app during normal lifespan
    mock_app_state_patch = patch("main.Request.app")
    
    with mock_app_state_patch as mock_app_state:
        # Construct mock dependencies
        mock_compiled_graph = AsyncMock()
        mock_compiled_graph.ainvoke.return_value = {
            "messages": [AsyncMock(content="Mocked LangGraph Success")],
            "error_flag": False,
            "user_intent": "CHAT"
        }
        
        # Attach to the mock request app state
        mock_app_state.state.llm = "mock_llm"
        mock_app_state.state.embedder = "mock_embedder"
        mock_app_state.state.vector_store = "mock_vector_store"
        mock_app_state.state.compiled_graph = mock_compiled_graph
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            headers = {"Authorization": f"Bearer {valid_token}"}
            response = await ac.post("/v1/chat", json={
                "session_id": "test_session",
                "message": "Hello LLM",
                "user_role": "Tester"
            }, headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert data["response_text"] == "Mocked LangGraph Success"
        assert data["error"] == False
        # Ensure the graph was actually called
        mock_compiled_graph.ainvoke.assert_called_once()


@pytest.mark.asyncio
@patch("main.generate_administrative_pdf", new_callable=AsyncMock)
async def test_4_pdf_generator_hook(mock_generate_pdf, valid_token):
    """Test 4: PDF Generator Hook triggers properly on DRAFT_MEMO intent."""
    
    mock_generate_pdf.return_value = "https://mock.local/MEMO_123.pdf"
    
    mock_app_state_patch = patch("main.Request.app")
    with mock_app_state_patch as mock_app_state:
        mock_compiled_graph = AsyncMock()
        mock_compiled_graph.ainvoke.return_value = {
            "messages": [AsyncMock(content="Here is your memo draft.")],
            "user_intent": "DRAFT_MEMO",
            "document_draft": "# Memo\nThis is a mocked memo.",
            "error_flag": False
        }
        
        mock_app_state.state.llm = "mock_llm"
        mock_app_state.state.embedder = "mock_embedder"
        mock_app_state.state.vector_store = "mock_vector_store"
        mock_app_state.state.compiled_graph = mock_compiled_graph
        
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            headers = {"Authorization": f"Bearer {valid_token}"}
            response = await ac.post("/v1/chat", json={
                "session_id": "pdf_session",
                "message": "Draft me a memo",
                "user_role": "Admin"
            }, headers=headers)
            
        assert response.status_code == 200
        data = response.json()
        # Verify the utility hooked intelligently to append the URL
        assert "https://mock.local/MEMO_123.pdf" in data["response_text"]
        
        # Verify standalone function actually hit
        mock_generate_pdf.assert_called_once_with(
            markdown_content="# Memo\nThis is a mocked memo.",
            document_type="MEMO",
            target_audience="Admin"
        )
