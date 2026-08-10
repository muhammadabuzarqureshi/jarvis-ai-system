import os
import chromadb
from chromadb.utils import embedding_functions

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "jarvis_memory_db")
REPOS_DIR = BASE_DIR
TARGET_REPOS = ["agency-agents", "G0DM0D3"]

# Use the default embedding function
sentence_transformer_ef = embedding_functions.DefaultEmbeddingFunction()

def get_chroma_client():
    return chromadb.PersistentClient(path=DB_PATH)

def index_repositories():
    client = get_chroma_client()
    # Create or get collection
    collection = client.get_or_create_collection(
        name="jarvis_knowledge",
        embedding_function=sentence_transformer_ef
    )
    
    documents = []
    metadatas = []
    ids = []
    
    chunk_size = 1000
    overlap = 200
    
    for repo in TARGET_REPOS:
        repo_path = os.path.join(REPOS_DIR, repo)
        if not os.path.exists(repo_path):
            print(f"Repo {repo} not found at {repo_path}")
            continue
            
        print(f"Indexing repository: {repo}")
        
        # extensions to include
        valid_exts = {'.py', '.md', '.txt', '.json', '.js', '.ts', '.html', '.css', '.sh', '.yaml', '.yml'}
        
        for root, _, files in os.walk(repo_path):
            if '.git' in root:
                continue
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext not in valid_exts:
                    continue
                
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        
                    # Split into chunks
                    if not content.strip():
                        continue
                        
                    start = 0
                    chunk_idx = 0
                    while start < len(content):
                        end = min(start + chunk_size, len(content))
                        chunk = content[start:end]
                        
                        documents.append(chunk)
                        relative_path = os.path.relpath(file_path, REPOS_DIR)
                        metadatas.append({"source": relative_path})
                        ids.append(f"{relative_path}_{chunk_idx}")
                        
                        start += (chunk_size - overlap)
                        chunk_idx += 1
                        
                except Exception as e:
                    # Ignore unreadable files
                    pass

    if documents:
        # Add to collection in batches
        batch_size = 5000
        for i in range(0, len(documents), batch_size):
            end = min(i + batch_size, len(documents))
            collection.upsert(
                documents=documents[i:end],
                metadatas=metadatas[i:end],
                ids=ids[i:end]
            )
        print(f"Indexed {len(documents)} chunks from repositories.")
    else:
        print("No documents found to index.")

def query_memory(query_text, n_results=3):
    client = get_chroma_client()
    try:
        collection = client.get_collection(
            name="jarvis_knowledge",
            embedding_function=sentence_transformer_ef
        )
        
        results = collection.query(
            query_texts=[query_text],
            n_results=n_results
        )
        
        if not results['documents'] or not results['documents'][0]:
            return ""
            
        context = "Relevant context from memory/codebase:\n"
        for doc, meta in zip(results['documents'][0], results['metadatas'][0]):
            context += f"\n--- {meta.get('source', 'Unknown')} ---\n{doc}\n"
            
        return context
    except Exception as e:
        return ""

if __name__ == "__main__":
    index_repositories()
