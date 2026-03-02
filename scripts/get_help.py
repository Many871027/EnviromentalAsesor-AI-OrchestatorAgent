import sys
import mlflow
with open("help_eval.txt", "w") as f:
    sys.stdout = f
    help(mlflow.genai.evaluate)
