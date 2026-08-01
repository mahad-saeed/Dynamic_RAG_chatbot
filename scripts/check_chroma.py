# check_chroma.py
import chromadb
from chromadb.utils import embedding_functions

embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="BAAI/bge-small-en-v1.5"
)
client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection(name="employees", embedding_function=embedding_fn)

result = collection.get(ids=["employee_1"])
print(result)