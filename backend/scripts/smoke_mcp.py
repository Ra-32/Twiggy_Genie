"""Real Streamable HTTP MCP client smoke test against a running backend."""
import asyncio
import os

import httpx
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    base = os.getenv("TWIGGY_BASE_URL", "http://127.0.0.1:8000")
    async with httpx.AsyncClient() as web:
        response = await web.post(base + "/api/eval/token", json={"diet": "veg", "allergens": ["peanut"],
                                                              "city": "Bengaluru", "budget": 500})
        response.raise_for_status()
        token = response.json()["token"]
    async with httpx2.AsyncClient(headers={"Authorization": "Bearer " + token}) as http:
        async with streamable_http_client(base + "/mcp", http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                names = {x.name for x in (await session.list_tools()).tools}
                expected = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
                            "place_order", "track_order", "cancel_order"}
                assert names == expected, names
                result = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                assert not result.is_error
                assert result.structured_content and "dishes" in result.structured_content
                result = await session.call_tool("add_to_cart", {"dish_id": "D0002", "quantity": 1})
                assert result.is_error  # nonveg dish for a vegetarian user
                result = await session.call_tool("place_order", {"confirmation_id": "invalid"})
                assert result.is_error
                print("MCP client: eight typed tools discovered; menu returned; unsafe dish and invalid confirmation rejected")


if __name__ == "__main__":
    asyncio.run(main())
