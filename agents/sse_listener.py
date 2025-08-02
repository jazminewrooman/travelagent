# sse_listener.py

import asyncio
import aiohttp
from trip_parser import TripParserAgent

agent = TripParserAgent()

async def handle_mcp_stream():
    url = "https://api.topcoder-dev.com/v6/mcp/sse"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                print(f"Failed to connect: {resp.status}")
                return
            print("Connected to MCP SSE stream.")
            async for line in resp.content:
                if line:
                    decoded = line.decode("utf-8").strip()
                    if decoded.startswith("data:"):
                        msg = decoded.removeprefix("data:").strip()
                        print(f"🔵 Incoming: {msg}")
                        result = agent.parse(msg)
                        print(f"🟢 Parsed: {result}")

if __name__ == "__main__":
    asyncio.run(handle_mcp_stream())
