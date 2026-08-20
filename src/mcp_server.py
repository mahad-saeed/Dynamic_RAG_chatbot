# src/mcp_server.py
import sys

# Redirect stdout to stderr during heavy imports, since MCP's stdio
# transport requires stdout to contain ONLY protocol messages — any
# stray print/warning from library setup (e.g. HF Hub warnings) would
# corrupt the JSON-RPC stream and break the client handshake.
_real_stdout = sys.stdout
sys.stdout = sys.stderr

from mcp.server.mcpserver import MCPServer
from chatbot import add_message_and_get_response
from typing import TypedDict


sys.stdout = _real_stdout  # restore stdout for the actual MCP protocol to use

mcp = MCPServer("employee-rag-chatbot")


class ChatResponse(TypedDict):
    thread_id: str
    answer: str

@mcp.tool()
def ask_employee_chatbot(message: str, thread_id: str | None = None) -> ChatResponse:
    """
    Ask a question about employees. Supports multi-turn conversations —
    pass the thread_id returned from a previous call to continue that
    conversation with full context.
    """
    new_thread_id, answer = add_message_and_get_response(thread_id, message)
    return {"thread_id": new_thread_id, "answer": answer}

if __name__ == "__main__":
    mcp.run()