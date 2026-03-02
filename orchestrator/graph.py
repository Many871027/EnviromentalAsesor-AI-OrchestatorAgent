from langgraph.graph import StateGraph, START, END
# Required for Persistence 
from langgraph.checkpoint.redis import RedisSaver

from .state import AsesorState
from .nodes import (
    intent_router_node,
    local_rag_node,
    memo_drafter_node,
    marketplace_injector_node,
    final_synthesizer_node
)

def build_orchestrator_graph() -> StateGraph:
    """Builds the orchestrator state graph outlining the control flow."""
    builder = StateGraph(AsesorState)
    
    # 1. Add all nodes
    builder.add_node("intent_router_node", intent_router_node)
    builder.add_node("local_rag_node", local_rag_node)
    builder.add_node("memo_drafter_node", memo_drafter_node)
    builder.add_node("marketplace_injector_node", marketplace_injector_node)
    builder.add_node("final_synthesizer_node", final_synthesizer_node)
    
    # 2. Graph Edges
    builder.add_edge(START, "intent_router_node")
    
    # Conditional edge from intent_router_node
    def route_intent(state: AsesorState) -> str:
        if state.get("error_flag"):
            return "final_synthesizer_node"
            
        intent = state.get("user_intent", "CHAT")
        if intent in ["REGULATION_SEARCH", "DRAFT_MEMO"]:
            return "local_rag_node"
        return "final_synthesizer_node"
        
    builder.add_conditional_edges("intent_router_node", route_intent, {
        "local_rag_node": "local_rag_node",
        "final_synthesizer_node": "final_synthesizer_node"
    })
    
    # Conditional edge from local_rag_node
    def route_rag(state: AsesorState) -> str:
        if state.get("error_flag"):
            # If TóarimEmbedder or Chroma fails, route to end response flow
            return "final_synthesizer_node"
            
        intent = state.get("user_intent", "")
        if intent == "DRAFT_MEMO":
            return "memo_drafter_node"
        return "marketplace_injector_node"
        
    builder.add_conditional_edges("local_rag_node", route_rag, {
        "memo_drafter_node": "memo_drafter_node",
        "marketplace_injector_node": "marketplace_injector_node",
        "final_synthesizer_node": "final_synthesizer_node"
    })
    
    # Direct route after drafting memo
    builder.add_edge("memo_drafter_node", "marketplace_injector_node")
    
    # Direct route to final synthesizer 
    builder.add_edge("marketplace_injector_node", "final_synthesizer_node")
    
    # Close the flow
    builder.add_edge("final_synthesizer_node", END)
    
    return builder

def get_compiled_graph(redis_url: str = "redis://localhost:6379"):
    """
    Builds and compiles the StateGraph. 
    Injects langgraph.checkpoint.redis.RedisSaver for memory.
    """
    builder = build_orchestrator_graph()
    
    try:
        checkpointer = RedisSaver.from_conn_string(redis_url)
        return builder.compile(checkpointer=checkpointer)
    except Exception as e:
        print(f"Warning: Failed to connect to Redis Saver. Running without checkpointer. Error: {e}")
        return builder.compile()
