from typing import Annotated, TypedDict, List
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

class AsesorState(TypedDict, total=False):
    """
    Graph state schema for Environmental Asesor.
    Maintains conversational memory and intermediate context variables.
    """
    messages: Annotated[List[AnyMessage], add_messages]
    user_intent: str
    retrieved_laws: str
    source_citations: List[str]  # Tracks metadata for strict LLM grounding
    document_draft: str
    marketplace_offer: str
    error_flag: bool
