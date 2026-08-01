# ingest_baseline.py

from dotenv import load_dotenv
import chromadb
from chromadb.utils import embedding_functions
from db import get_connection
from chunking import build_chunk_text
import os
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

# --- DB connection ---
conn = get_connection()
cursor = conn.cursor(dictionary=True)

# --- Join across all 3 tables to build a full picture of each employee ---
query = """
SELECT
    e.employee_id, e.first_name, e.last_name, e.email, e.hire_date, e.bio,
    d.department_name, d.location,
    r.title AS role_title, r.level AS role_level,
    m.first_name AS manager_first_name, m.last_name AS manager_last_name
FROM employees e
LEFT JOIN departments d ON e.department_id = d.department_id
LEFT JOIN roles r ON e.role_id = r.role_id
LEFT JOIN employees m ON e.manager_id = m.employee_id
WHERE e.deleted_at IS NULL
"""
cursor.execute(query)
rows = cursor.fetchall()
cursor.close()
conn.close()

print(f"Fetched {len(rows)} employees from MySQL.")

# --- Set up ChromaDB ---
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="BAAI/bge-small-en-v1.5"
)
CHROMA_PATH = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(
    name="employees",
    embedding_function=embedding_fn
)

# --- Insert everything ---
ids = [f"employee_{row['employee_id']}" for row in rows]
documents = [build_chunk_text(row) for row in rows]
metadatas = [{"employee_id": row["employee_id"]} for row in rows]

collection.add(ids=ids, documents=documents, metadatas=metadatas)

print(f"Ingested {len(ids)} employee chunks into ChromaDB.")

results = collection.query(query_texts=["who works in engineering"], n_results=3)
for doc in results['documents'][0]:
    print(doc)
    print("---")