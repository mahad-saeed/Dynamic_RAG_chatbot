import os
from dotenv import load_dotenv
import chromadb
from chromadb.utils import embedding_functions
from groq import Groq
import uuid
from db import get_connection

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

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MODEL_NAME = "openai/gpt-oss-20b"


def retrieve(query: str, n_results: int = 5) -> list[str]:
    """Return the top-n most relevant employee chunks for a query."""
    results = collection.query(query_texts=[query], n_results=n_results)
    return results["documents"][0]


def create_thread() -> str:
    """Create a new conversation thread, return its ID."""
    thread_id = str(uuid.uuid4())
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO threads (thread_id) VALUES (%s)", (thread_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return thread_id


def save_message(thread_id: str, role: str, content: str):
    """Persist a single message (user or assistant) to a thread."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (thread_id, role, content) VALUES (%s, %s, %s)",
        (thread_id, role, content)
    )
    conn.commit()
    cursor.close()
    conn.close()


def get_thread_history(thread_id: str) -> list[dict]:
    """Fetch all messages for a thread, oldest to newest, in Groq's expected format."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT role, content FROM messages WHERE thread_id = %s ORDER BY created_at",
        (thread_id,)
    )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return [{"role": row["role"], "content": row["content"]} for row in rows]


def rewrite_query(history: list[dict], user_message: str) -> str:
    """
    Rewrite a follow-up question into a standalone question using conversation
    history, so retrieval works even when the question relies on prior context
    (e.g. pronouns like 'she'/'they'). Returns the message unchanged if there's
    no history yet.
    """
    if not history:
        return user_message

    history_text = "\n".join(f"{msg['role']}: {msg['content']}" for msg in history[-6:])

    rewrite_prompt = (
        "Given the conversation history and a follow-up question, rewrite the "
        "follow-up into a standalone question that contains all necessary context "
        "(e.g. replace pronouns like 'she'/'they'/'it' with the actual name/thing "
        "being referred to). If the follow-up is already standalone, return it "
        "unchanged. Return ONLY the rewritten question, nothing else.\n\n"
        f"Conversation history:\n{history_text}\n\n"
        f"Follow-up question: {user_message}\n\n"
        f"Standalone question:"
    )

    response = groq_client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": rewrite_prompt}],
        temperature=0,
    )
    return response.choices[0].message.content.strip()


def add_message_and_get_response(thread_id: str | None, user_message: str) -> tuple[str, str]:
    """
    Main entry point: add a user message to a thread (creating one if needed),
    retrieve relevant context, generate a grounded answer, and persist it.
    Returns (thread_id, answer).
    """
    if thread_id is None:
        thread_id = create_thread()

    # Fetch history BEFORE saving the new message, to avoid duplicating
    # the current message in both "history" and "current input"
    history = get_thread_history(thread_id)
    save_message(thread_id, "user", user_message)

    # Retrieval uses a rewritten, standalone version of the query, not the
    # raw follow-up — see rewrite_query() docstring for why
    standalone_query = rewrite_query(history, user_message)
    retrieved_chunks = retrieve(standalone_query)
    context = "\n\n".join(retrieved_chunks)

    system_prompt = (
        "You are an HR assistant. Answer the user's question using ONLY the "
        "employee information provided in the context below. If the context "
        "doesn't contain enough information to answer, say so explicitly — "
        "do not make up information.\n\n"
        f"Context:\n{context}"
    )

    messages = [{"role": "system", "content": system_prompt}] + history + [
        {"role": "user", "content": user_message}
    ]

    response = groq_client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=0.2,
    )
    answer = response.choices[0].message.content

    save_message(thread_id, "assistant", answer)
    return thread_id, answer


if __name__ == "__main__":
    print("Employee RAG chatbot. Type 'exit' to quit.\n")
    thread_id = None
    while True:
        query = input("You: ").strip()
        if not query:
            continue
        if query.lower() in ("exit", "quit"):
            break
        thread_id, answer = add_message_and_get_response(thread_id, query)
        print(f"\nAssistant: {answer}\n")