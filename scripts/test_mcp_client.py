# scripts/test_mcp_client.py
import asyncio
import sys
sys.path.append("src")
from mcp import Client
from mcp_server import mcp

async def main():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "ask_employee_chatbot",
            {"message": "who is Sara Khan?"}
        )
        print("content:", result.content)
        print("structured_content:", result.structured_content)
asyncio.run(main())