import os
import chromadb
from dotenv import load_dotenv

load_dotenv()

# Connect to the ChromaDB running in Docker
client = chromadb.HttpClient(host="localhost", port=8001)

# Get the existing collection
try:
    collection = client.get_collection(name="langchain")
    
    # Get collection info
    count = collection.count()
    print(f"Total chunks in vector database: {count}")
    
    # Fetch a sample to get unique sources
    results = collection.get(
        limit=10000,
        include=["metadatas"]
    )
    
    # Extract unique source filenames
    sources = set()
    for metadata in results['metadatas']:
        if metadata and 'source' in metadata:
            source_path = metadata['source']
            filename = os.path.basename(source_path)
            sources.add(filename)
            
    print("\nUnique files ingested into the database:")
    for s in sorted(sources):
        print(f" - {s}")
        
except Exception as e:
    print(f"Error accessing ChromaDB: {e}")
