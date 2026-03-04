import os
import mlflow
from mlflow.entities.model_registry import PromptModelConfig
from dotenv import load_dotenv

def register_prompts():
    load_dotenv()
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5000"))
    
    print("Registering MLflow Prompts...")

    # Configuration for Groq model
    config = PromptModelConfig(
        model_name="llama-3.1-8b-instant",
        temperature=0.2,
        max_tokens=2048
    )

    # Register the environmental-memo-drafter prompt
    prompt_template = (
        "You are an AI Environmental & Safety assistant.\n"
        "Given the following legal and regulatory documents, answer the user's question.\n"
        "Only use information from the provided documents. If the documents "
        "don't contain relevant information, say so clearly. "
        "You MUST cite the [Source: X] in your response.\n\n"
        "DOCUMENTS:\n"
        "{{laws}}\n\n"
        "SYSTEM CONTEXT:\n"
        "User Intent: {{intent}}\n"
        "Document Draft Check: {{draft}}\n"
        "Offer to include: {{offer}}\n"
        "*Transparency Disclaimer: This is an educational catalog recommendation "
        "provided in accordance with institutional guidelines.*\n\n"
        "QUESTION: {{request}}\n"
    )

    model_version = mlflow.genai.register_prompt(
        name="environmental-memo-drafter",
        template=prompt_template,
        model_config=config,
        commit_message="Initial memo drafting prompt using MLflow Registry"
    )
    
    # Set alias for the registered prompt using the dynamic version
    mlflow.genai.set_prompt_alias(name="environmental-memo-drafter", alias="production", version=model_version.version)
    
    print(f"Successfully registered 'environmental-memo-drafter' (v{model_version.version}) with alias 'production'.")

if __name__ == "__main__":
    register_prompts()
