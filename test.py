import asyncio, json
from tools import allocate_budget_from_trip

async def main():
    res = await allocate_budget_from_trip(
        dest_city="New York",
        date_from="2025-10-02",
        date_to="2025-10-05",
        total_budget="5000",
        user_prompt="I want to go to New York for a weekend",
        date_format="%Y-%m-%d"
    )
    print(res)  # aquí sí stdout; no es MCP

if __name__ == "__main__":
    asyncio.run(main())
