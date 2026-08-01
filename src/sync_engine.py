# sync_engine.py

from dotenv import load_dotenv
import os
import chromadb
from chromadb.utils import embedding_functions
from datetime import datetime
from db import get_connection
from chunking import build_chunk_text

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="BAAI/bge-small-en-v1.5"
)
CHROMA_PATH = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(
    name="employees",
    embedding_function=embedding_fn
)


def get_last_sync_time(cursor):
    cursor.execute("SELECT last_sync_time FROM sync_metadata WHERE id = 1")
    return cursor.fetchone()["last_sync_time"]

def update_last_sync_time(cursor, sync_start_time):
    cursor.execute(
        "UPDATE sync_metadata SET last_sync_time = %s WHERE id = 1",
        (sync_start_time,)
    )

def run_sync():
    sync_start_time = datetime.now()  # captured BEFORE we query — explained below

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    last_sync = get_last_sync_time(cursor)
    print(f"Last sync: {last_sync}")

    query = """
    SELECT
        e.employee_id, e.first_name, e.last_name, e.email, e.hire_date, e.bio,
        e.deleted_at,
        d.department_name, d.location,
        r.title AS role_title, r.level AS role_level,
        m.first_name AS manager_first_name, m.last_name AS manager_last_name
    FROM employees e
    LEFT JOIN departments d ON e.department_id = d.department_id
    LEFT JOIN roles r ON e.role_id = r.role_id
    LEFT JOIN employees m ON e.manager_id = m.employee_id
    WHERE e.updated_at > %s
    """
    cursor.execute(query, (last_sync,))
    changed_rows = cursor.fetchall()

    print(f"Found {len(changed_rows)} changed row(s).")

    upserts_ids, upserts_docs, upserts_meta = [], [], []
    delete_ids = []

    for row in changed_rows:
        chroma_id = f"employee_{row['employee_id']}"
        if row["deleted_at"] is not None:
            delete_ids.append(chroma_id)
        else:
            upserts_ids.append(chroma_id)
            upserts_docs.append(build_chunk_text(row))
            upserts_meta.append({"employee_id": row["employee_id"]})

    if upserts_ids:
        collection.upsert(ids=upserts_ids, documents=upserts_docs, metadatas=upserts_meta)
        print(f"Upserted {len(upserts_ids)} employee(s).")

    if delete_ids:
        collection.delete(ids=delete_ids)
        print(f"Deleted {len(delete_ids)} employee(s) from ChromaDB.")

    update_last_sync_time(cursor, sync_start_time)
    conn.commit()
    cursor.close()
    conn.close()

    print(f"Sync complete. New last_sync_time: {sync_start_time}")

if __name__ == "__main__":
    run_sync()
    