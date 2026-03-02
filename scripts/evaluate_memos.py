import os
import mlflow
import pandas as pd
from mlflow.genai.scorers import Correctness, Guidelines
from dotenv import load_dotenv

from orchestrator.state import AsesorState
from orchestrator import get_compiled_graph

load_dotenv()

# We need the graph to generate responses during evaluation
redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379")
graph = get_compiled_graph(redis_url=redis_url)

def run_memo_drafter_graph(request: str) -> str:
    """
    Called by MLflow for each row automatically in 3.10.0+.
    """""
    config = {
        "configurable": {
            "thread_id": "mlflow-eval-thread"
        }
    }

    from langchain_core.messages import HumanMessage
        
    try:
        state = {"messages": [HumanMessage(content=request)]}
            
        from langchain_groq import ChatGroq
        from toarim_embedder import TóarimEmbedder
        from langchain_chroma import Chroma
            
        llm = ChatGroq(model="llama-3.1-8b-instant")
        embedder = TóarimEmbedder()
        vector_store = Chroma(collection_name="langchain", persist_directory="./chroma_db", embedding_function=embedder)
            
        config["configurable"]["llm"] = llm
        config["configurable"]["embedder"] = embedder
        config["configurable"]["vector_store"] = vector_store
            
        import asyncio
        output_state = asyncio.run(graph.ainvoke(state, config=config))
            
        message = output_state.get("messages", [])[-1].content if output_state.get("messages") else ""
        return message
    except Exception as e:
        return f"Error: {e}"


def run_evaluation():
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    mlflow.set_experiment(os.environ.get("MLFLOW_EXPERIMENT_NAME", "EnvironmentalAsesor_Prod"))

    print("Running MLflow LLM Evaluation...")

    # MLflow 3.10 Expects 'inputs' as dictionaries and 'expectations' as the target column by default.
    eval_data = pd.DataFrame([
        {
            "inputs": {"request": "Queremos un memo para notificar a todo el personal de la empresa sobre el nuevo protocolo de uso de guantes protectores según el reglamento ambiental."},
            "expectations": {"expected_response": "El documento debe estar en formato de memorándum y citar normas de seguridad, mencionando también una oferta de capacitación en seguridad."}
        },
        {
            "inputs": {"request": "Dame un reporte sobre las obligaciones de los empleados"},
            "expectations": {"expected_response": "Debe citar las obligaciones de los trabajadores indicadas en los reglamentos o contrato y tener estructura formal."}
        }
    ])

    # Evaluators
    professionalism_scorer = Guidelines(
        name="professional_memo_format", 
        guidelines="The answer must be formatted as a formal administrative memo or report, avoiding overly casual language."
    )

    if "OPENAI_API_KEY" not in os.environ:
         print("Warning: Evaluators like Correctness() typically require OPENAI_API_KEY to act as the judge LLM.")

    with mlflow.start_run(run_name="memo_generation_eval"):
        results = mlflow.genai.evaluate(
            data=eval_data,
            predict_fn=run_memo_drafter_graph,
            scorers=[
                professionalism_scorer
            ]
        )

    print(f"Evaluation complete. Results:")
    print(results.metrics)
    
if __name__ == "__main__":
    run_evaluation()
