import traceback
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig

from .tools import fetch_educational_offer, EducationMatchInput

from .state import AsesorState

async def intent_router_node(state: AsesorState, config: RunnableConfig) -> dict:
    """Evaluates the last human message and classifies intent."""
    messages = state.get("messages", [])
    if not messages:
        return {"user_intent": "CHAT"}
    
    last_msg = messages[-1].content.lower()
    
    try:
        llm = config.get("configurable", {}).get("llm")
        if not llm:
            raise ValueError("LLM not provided in config")
            
        prompt = ChatPromptTemplate.from_template(
            "Classify the following user message into exactly one of these intents:\n"
            "- 'REGULATION_SEARCH' (if asking about hospital protocols, safety regulations, or environmental laws)\n"
            "- 'DRAFT_MEMO' (if asking for a formal memo, administrative act, or document draft)\n"
            "- 'CHAT' (for general conversation, greetings, or unclear requests)\n\n"
            "Message: {message}\n\n"
            "Respond with ONLY the literal string of the intent."
        )
        
        chain = prompt | llm
        response = await chain.ainvoke({"message": last_msg})
        
        intent = response.content.strip().replace("'", "").replace('"', "").upper()
        if intent not in ["REGULATION_SEARCH", "DRAFT_MEMO", "CHAT"]:
            intent = "CHAT"
            
        return {"user_intent": intent}
    except Exception as e:
        print(f"Error in intent_router_node: {e}")
        return {"user_intent": "CHAT", "error_flag": True}


async def local_rag_node(state: AsesorState, config: RunnableConfig) -> dict:
    """Queries local ChromaDB vector store using the last human message.
    Uses similarity_score_threshold with k=8 for wider retrieval with quality filtering."""
    messages = state.get("messages", [])
    if not messages:
        return {"retrieved_laws": "", "source_citations": []}
    
    last_msg = messages[-1].content
    
    try:
        vector_store = config.get("configurable", {}).get("vector_store")
        if not vector_store:
            raise ValueError("Vector store not provided in config")
        
        # Wider retrieval net (k=8) per spec §3.2
        # Note: similarity_score_threshold is not used because TóarimEmbedder
        # scores fall outside LangChain's expected [0,1] range.
        retriever = vector_store.as_retriever(
            search_kwargs={"k": 8}
        )
        
        docs = await retriever.ainvoke(last_msg)
        
        # Format with source metadata for LLM grounding
        retrieved_laws = "\n\n".join(
            f"[Source: {doc.metadata.get('source', 'unknown')}]\n{doc.page_content}"
            for doc in docs
        )
        
        citations = list(set(
            doc.metadata.get('source', 'unknown') for doc in docs
        ))
        
        return {
            "retrieved_laws": retrieved_laws,
            "source_citations": citations
        }
        
    except Exception as e:
        print(f"Error in local_rag_node: {e}")
        traceback.print_exc()
        # Fallback requirement: set error flag immediately
        return {"error_flag": True, "retrieved_laws": "", "source_citations": []}


async def memo_drafter_node(state: AsesorState, config: RunnableConfig) -> dict:
    """Uses ChatGroq and LCEL to format an administrative memo incorporating retrieved laws."""
    if state.get("error_flag"):
        return {"document_draft": ""}
        
    messages = state.get("messages", [])
    last_msg = messages[-1].content if messages else ""
    laws = state.get("retrieved_laws", "")
    
    try:
        llm = config.get("configurable", {}).get("llm")
        if not llm:
            raise ValueError("LLM not provided in config")
        
        prompt = ChatPromptTemplate.from_template(
            "Generate a formal administrative memo based on the following regulations. "
            "Format the output appropriately so it can be used for downstream PDF generation (e.g. valid Markdown). "
            "You MUST cite the provided laws directly inline.\n\n"
            "Regulations:\n{laws}\n\n"
            "User Request:\n{request}\n\n"
            "Draft the Memo:"
        )
        chain = prompt | llm
        
        response = await chain.ainvoke({"laws": laws, "request": last_msg})
        return {"document_draft": response.content}
    except Exception as e:
        print(f"Error in memo_drafter_node: {e}")
        return {"error_flag": True, "document_draft": ""}


async def marketplace_injector_node(state: AsesorState, config: RunnableConfig) -> dict:
    """Analyzes intent and retrieved laws to inject an educational catalog offer using local capabilities."""
    if state.get("error_flag"):
        return {"marketplace_offer": ""}
        
    laws = state.get("retrieved_laws", "")
    messages = state.get("messages", [])
    last_msg = messages[-1].content if messages else ""
    
    try:
        # Use LLM to extract keywords for the match tool
        llm = config.get("configurable", {}).get("llm")
        if not llm:
            raise ValueError("LLM not provided in config")
            
        structured_llm = llm.with_structured_output(EducationMatchInput)
        
        prompt = ChatPromptTemplate.from_template(
            "Extract the key environmental, safety, or compliance topics from the user request and retrieved laws.\n"
            "Request: {request}\n"
            "Laws limit context: {laws}\n"
        )
        chain = prompt | structured_llm
        
        extraction = await chain.ainvoke({"request": last_msg, "laws": laws[:500]}) # Limit laws to avoid massive context overhead
        
        # Invoke the tools.py function dynamically
        offer_dict = await fetch_educational_offer(
            environmental_keywords=extraction.environmental_keywords,
            user_role=extraction.user_role
        )
        
        # Format the fetched JSON dictionary into a string
        offer_text = (
            f"Course Recommendation: {offer_dict['course_name']}\n"
            f"Discount Code: {offer_dict['discount_code']}\n"
            f"Link: {offer_dict['affiliate_url']}\n\n"
            f"{offer_dict['disclaimer']}"
        )
        
        return {"marketplace_offer": offer_text}
        
    except Exception as e:
        print(f"Error in marketplace_injector_node: {e}")
        # Fall back to hardcoded format safely if LLM extraction or tool fails
        return {"marketplace_offer": "Consider enrolling in our advanced Environmental Safety Diploma."}


async def final_synthesizer_node(state: AsesorState, config: RunnableConfig) -> dict:
    """Compiles the final AI response weaving in memo and marketplace data."""
    # Zero-Gravity Fallback Handling
    if state.get("error_flag"):
        err_msg = AIMessage(content="System Notice: Local institutional archives are temporarily offline or an internal error occurred. To preserve data sovereignty, we are not using external fallbacks for this request. Please try again later.")
        return {"messages": [err_msg]}
        
    try:
        llm = config.get("configurable", {}).get("llm")
        if not llm:
            raise ValueError("LLM not provided in config")
            
        intent = state.get("user_intent", "")
        draft = state.get("document_draft", "")
        offer = state.get("marketplace_offer", "")
        laws = state.get("retrieved_laws", "")
        
        messages = state.get("messages", [])
        last_msg = messages[-1].content if messages else ""
        
        prompt = ChatPromptTemplate.from_template(
            "You are an AI Environmental & Safety assistant.\n"
            "Given the following legal and regulatory documents, answer the user's question.\n"
            "Only use information from the provided documents. If the documents "
            "don't contain relevant information, say so clearly. "
            "You MUST cite the [Source: X] in your response.\n\n"
            "DOCUMENTS:\n"
            "{laws}\n\n"
            "SYSTEM CONTEXT:\n"
            "User Intent: {intent}\n"
            "Document Draft Check: {draft}\n"
            "Offer to include: {offer}\n"
            "*Transparency Disclaimer: This is an educational catalog recommendation "
            "provided in accordance with institutional guidelines.*\n\n"
            "QUESTION: {request}\n"
        )
        
        chain = prompt | llm
        
        response = await chain.ainvoke({
            "intent": intent,
            "draft": "Draft Generated." if draft else "None",
            "offer": offer,
            "laws": laws if laws else "None",
            "request": last_msg
        })
        return {"messages": [AIMessage(content=response.content)]}
    except Exception as e:
        print(f"Error in final_synthesizer_node: {e}")
        # Secondary safety net
        err_msg = AIMessage(content="I apologize, but an internal error occurred while compiling the final response.")
        return {"messages": [err_msg], "error_flag": True}
