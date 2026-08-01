# chatbot.py
import os
from dotenv import load_dotenv
import chromadb
from chromadb.utils import embedding_functions
from groq import Groq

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


def retrieve(query: str, n_results: int = 5) -> list[str]:
    """Return the top-n most relevant employee chunks for a query."""
    results = collection.query(query_texts=[query], n_results=n_results)
    return results["documents"][0]


def generate_answer(query: str, retrieved_chunks: list[str]) -> str:
    """Given a question and retrieved context, ask the LLM to answer grounded in it."""
    context = "\n\n".join(retrieved_chunks)

    system_prompt = (
        "You are an HR assistant. Answer the user's question using ONLY the "
        "employee information provided in the context below. If the context "
        "doesn't contain enough information to answer, say so explicitly — "
        "do not make up information.\n\n"
        f"Context:\n{context}"
    )

    response = groq_client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content


def ask(query: str) -> str:
    """End-to-end: retrieve + generate."""
    chunks = retrieve(query)
    return generate_answer(query, chunks)


if __name__ == "__main__":
    print("Employee RAG chatbot. Type 'exit' to quit.\n")
    while True:
        query = input("You: ").strip()
        if query.lower() in ("exit", "quit"):
            break
        answer = ask(query)
        print(f"\nAssistant: {answer}\n")