"""Real Streamable HTTP MCP client smoke test against a running backend."""
import asyncio
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    base = os.getenv("TWIGGY_BASE_URL", "http://127.0.0.1:8000")
    async with httpx.AsyncClient() as web:
        response = await web.post(base + "/api/eval/token", json={"diet": "veg", "allergens": ["peanut"],
                                                              "city": "Bengaluru", "budget": 5000})
        response.raise_for_status()
        token = response.json()["token"]
    async with httpx.AsyncClient(headers={"Authorization": "Bearer " + token}) as http:
        async with streamable_http_client(base + "/mcp", http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                names = {x.name for x in (await session.list_tools()).tools}
                expected = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
                            "place_order", "track_order", "cancel_order"}
                assert names == expected, names
                search = await session.call_tool("search_restaurants", {})
                assert not search.is_error and search.structured_content["result"]
                restaurant_id = search.structured_content["result"][0]["id"]
                menu = await session.call_tool("get_menu", {"restaurant_id": restaurant_id})
                assert not menu.is_error and menu.structured_content["dishes"]
                result = await session.call_tool("add_to_cart", {"dish_id": "D0002", "quantity": 1})
                assert result.is_error  # nonveg dish for a vegetarian user
                result = await session.call_tool("place_order", {"confirmation_id": "invalid"})
                assert result.is_error
                dish = next(d for d in menu.structured_content["dishes"]
                            if d["safe_for_profile"] and d["price"] <= 2000)
                added = await session.call_tool("add_to_cart", {"dish_id": dish["id"], "quantity": 1})
                assert not added.is_error and added.structured_content["items"]
                cart = await session.call_tool("view_cart", {})
                assert not cart.is_error and cart.structured_content["total"] == dish["price"]
                preview = await session.call_tool("preview_order", {})
                assert not preview.is_error and preview.structured_content["confirmation_id"]
                placed = await session.call_tool("place_order", {"confirmation_id": preview.structured_content["confirmation_id"]})
                assert not placed.is_error and placed.structured_content["status"] == "PLACED"
                order_id = placed.structured_content["order_id"]
                tracked = await session.call_tool("track_order", {"order_id": order_id})
                assert not tracked.is_error and tracked.structured_content["order_id"] == order_id
                cancelled = await session.call_tool("cancel_order", {"order_id": order_id})
                assert not cancelled.is_error and cancelled.structured_content["status"] == "CANCELLED"
                print("MCP client: all eight tools called; safe checkout, tracking and cancellation passed; unsafe dish and invalid confirmation rejected")


if __name__ == "__main__":
    asyncio.run(main())
