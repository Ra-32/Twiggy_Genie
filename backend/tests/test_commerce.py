from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import Dish, Restaurant
from sqlalchemy import select
import pytest


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as active:
        yield active


def token(client, diet="veg", allergens=None, budget=500):
    response = client.post("/api/eval/token", json={"diet": diet, "allergens": allergens or [],
                                                   "city": "Bengaluru", "budget": budget})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["token"]}


def test_allergen_and_diet_enforced_in_cart(client):
    with SessionLocal() as db:
        egg = db.scalar(select(Dish).join(Restaurant).where(Restaurant.city == "Bengaluru",
                        Restaurant.is_open.is_(True), Dish.veg_type == "egg"))
        peanut = next(d for d in db.scalars(select(Dish).join(Restaurant).where(Restaurant.city == "Bengaluru",
                           Restaurant.is_open.is_(True))) if "peanut" in d.allergens)
    auth = token(client, allergens=["peanut"], budget=5000)
    assert client.put("/api/cart/items", headers=auth, json={"dish_id": egg.id, "quantity": 1}).json()["error"] == "unsafe_dish"
    assert client.put("/api/cart/items", headers=auth, json={"dish_id": peanut.id, "quantity": 1}).json()["error"] == "unsafe_dish"


def test_confirmation_is_scoped_single_use_and_invalidated_by_cart_edit(client):
    a, b = token(client), token(client)
    assert client.post("/api/orders", headers=a, json={"confirmation_id": "missing"}).status_code == 400
    assert client.put("/api/cart/items", headers=a, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    first = client.post("/api/orders/preview", headers=a, json={}).json()["confirmation_id"]
    assert client.post("/api/orders", headers=b, json={"confirmation_id": first}).status_code == 400
    assert client.put("/api/cart/items", headers=a, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    assert client.post("/api/orders", headers=a, json={"confirmation_id": first}).json()["error"] == "cart_changed"
    second = client.post("/api/orders/preview", headers=a, json={}).json()["confirmation_id"]
    placed = client.post("/api/orders", headers=a, json={"confirmation_id": second})
    assert placed.status_code == 200
    assert client.post("/api/orders", headers=a, json={"confirmation_id": second}).json()["error"] == "invalid_confirmation"
    assert client.get("/api/orders/" + placed.json()["order_id"], headers=b).status_code == 404


def test_closed_restaurant_rejected(client):
    with SessionLocal() as db:
        closed = db.scalar(select(Restaurant).where(Restaurant.city == "Bengaluru", Restaurant.is_open.is_(False)))
        dish_id = closed.dishes[0].id
    auth = token(client, diet="nonveg", budget=5000)
    result = client.put("/api/cart/items", headers=auth, json={"dish_id": dish_id, "quantity": 1})
    assert result.status_code == 400
    assert result.json()["error"] == "restaurant_unavailable"


def test_budget_jain_and_eggetarian_rules(client):
    low_budget = token(client, budget=300)
    result = client.put("/api/cart/items", headers=low_budget, json={"dish_id": "D0001", "quantity": 1})
    assert result.json()["error"] == "over_budget"
    jain = token(client, diet="jain", budget=5000)
    assert client.put("/api/cart/items", headers=jain, json={"dish_id": "D0001", "quantity": 1}).json()["error"] == "unsafe_dish"
    egg = token(client, diet="eggetarian", budget=5000)
    assert client.put("/api/cart/items", headers=egg, json={"dish_id": "D0002", "quantity": 1}).json()["error"] == "unsafe_dish"


def test_high_value_needs_second_approval(client):
    auth = token(client, budget=5000)
    assert client.put("/api/cart/items", headers=auth, json={"dish_id": "D0001", "quantity": 7}).status_code == 200
    first = client.post("/api/orders/preview", headers=auth, json={}).json()
    assert first["requires_extra_approval"] is True
    assert first["confirmation_id"] is None
    second = client.post("/api/orders/preview", headers=auth, json={"high_value_approved": True}).json()
    assert second["confirmation_id"]


def test_mcp_requires_bearer_token(client):
    assert client.post("/mcp", json={}).status_code == 401


def test_genie_order_history_reads_current_users_orders(client):
    auth = token(client, budget=5000)
    before = client.post("/api/chat", headers=auth, json={"message": "How many orders have I placed?"})
    assert "placed 0 orders" in before.text
    assert client.put("/api/cart/items", headers=auth, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    confirmation = client.post("/api/orders/preview", headers=auth, json={}).json()["confirmation_id"]
    placed = client.post("/api/orders", headers=auth, json={"confirmation_id": confirmation}).json()
    after = client.post("/api/chat", headers=auth, json={"message": "How many orders have I placed?"})
    assert "placed 1 order" in after.text
    assert placed["order_id"][:8] in after.text
    assert "Mysore Masala Dosa" in after.text


def test_requested_price_and_eta_are_enforced(client):
    auth = token(client, budget=5000)
    price = client.put("/api/cart/items", headers=auth,
                       json={"dish_id": "D0001", "quantity": 1, "max_total": 300})
    assert price.json()["error"] == "over_requested_limit"
    eta = client.put("/api/cart/items", headers=auth,
                     json={"dish_id": "D0001", "quantity": 1, "max_eta_minutes": 1})
    assert eta.json()["error"] == "eta_exceeded"


def test_agent_limit_parser():
    from app.agent import requested_limits
    assert requested_limits(["spicy under 300 arriving in 30 minutes"]) == {"max_total": 300, "max_eta_minutes": 30}
    assert requested_limits(["arrive within 30 minutes"]) == {"max_eta_minutes": 30}


def test_group_invite_guest_safety_owner_checkout_and_preview(client):
    owner = token(client, diet="veg", budget=2000)
    guest = token(client, diet="veg", budget=1000)
    group = client.post("/api/groups", headers=owner, json={"restaurant_id": "R001"})
    assert group.status_code == 200
    code = group.json()["invite_code"]
    assert client.get(f"/api/groups/{code}").status_code == 401
    assert client.get(f"/api/groups/{code}", headers=owner).json()["is_owner"] is True
    assert client.get(f"/api/groups/{code}", headers=guest).json()["is_owner"] is False
    assert client.post(f"/api/groups/{code}/items", json={"guest_name": "Guest", "dish_id": "D0001", "quantity": 1}).status_code == 401
    added = client.post(f"/api/groups/{code}/items", headers=guest,
                        json={"guest_name": "Guest", "dish_id": "D0001", "quantity": 1})
    assert added.status_code == 200
    assert added.json()["items"][0]["guest_name"] == "Guest"
    assert client.post(f"/api/groups/{code}/checkout", headers=guest).status_code == 404
    moved = client.post(f"/api/groups/{code}/checkout", headers=owner)
    assert moved.status_code == 200
    assert moved.json()["cart"]["total"] == 343
    assert client.get(f"/api/groups/{code}", headers=owner).json()["status"] == "CHECKOUT"
    assert client.post("/api/orders/preview", headers=owner, json={}).json()["confirmation_id"]
    assert client.post(f"/api/groups/{code}/items", headers=guest,
                       json={"guest_name": "Guest", "dish_id": "D0001", "quantity": 1}).status_code == 404


def test_profile_changes_clear_unsafe_cart_and_invalidate_preview(client):
    auth = token(client, diet="veg", budget=1000)
    assert client.put("/api/cart/items", headers=auth, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    confirmation = client.post("/api/orders/preview", headers=auth, json={}).json()["confirmation_id"]
    updated = client.put("/api/profile", headers=auth, json={"city": "Mumbai", "diet": "veg",
                          "allergens": [], "budget": 1000, "address": "Test address"})
    assert updated.status_code == 200
    assert updated.json()["city"] == "Mumbai"
    assert client.get("/api/cart", headers=auth).json()["items"] == []
    assert client.post("/api/orders", headers=auth, json={"confirmation_id": confirmation}).status_code == 400


def test_orders_list_is_private(client):
    a, b = token(client, budget=1000), token(client, budget=1000)
    assert client.put("/api/cart/items", headers=a, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    confirmation = client.post("/api/orders/preview", headers=a, json={}).json()["confirmation_id"]
    placed = client.post("/api/orders", headers=a, json={"confirmation_id": confirmation})
    assert placed.status_code == 200
    assert client.get("/api/orders", headers=b).json() == []
    own = client.get("/api/orders", headers=a).json()
    assert own[0]["order_id"] == placed.json()["order_id"]
    assert own[0]["items"][0]["name"]


def test_genie_uses_one_backup_after_primary_rate_limit(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from app import agent

    class Limited(Exception):
        pass

    calls = []

    async def create(**kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == agent.MODEL:
            raise Limited()
        return "backup reply"

    monkeypatch.setattr(agent, "RateLimitError", Limited)
    agent._blocked_models.clear()
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    assert asyncio.run(agent.completion_with_fallback(client, [], [])) == "backup reply"
    assert calls == [agent.MODEL, agent.FALLBACK_MODEL]
    calls.clear()
    assert asyncio.run(agent.completion_with_fallback(client, [], [])) == "backup reply"
    assert calls == [agent.FALLBACK_MODEL]
    agent._blocked_models.clear()


def test_restaurant_filters_use_price_rating_and_eta(client):
    auth = token(client, budget=2000)
    rows = client.get("/api/restaurants", headers=auth, params={"max_price": 400,
        "min_rating": 4.0, "max_eta_minutes": 60, "veg_only": True})
    assert rows.status_code == 200
    assert rows.json()
    for restaurant in rows.json():
        assert restaurant["min_price"] <= 400
        assert restaurant["rating"] >= 4.0
        assert restaurant["min_delivery_eta_minutes"] <= 60


def test_past_order_usual_and_private_status_stream(client):
    auth, other = token(client, budget=1000), token(client, budget=1000)
    assert client.put("/api/cart/items", headers=auth, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    confirmation = client.post("/api/orders/preview", headers=auth, json={}).json()["confirmation_id"]
    order_id = client.post("/api/orders", headers=auth, json={"confirmation_id": confirmation}).json()["order_id"]
    usual = client.get("/api/recommendations/usual", headers=auth).json()["suggestion"]
    assert usual["dish"]["id"] == "D0001"
    assert client.get("/api/recommendations/usual", headers=other).json()["suggestion"] is None
    assert client.get(f"/api/orders/{order_id}/events", headers=other).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=auth).status_code == 200
    events = client.get(f"/api/orders/{order_id}/events", headers=auth)
    assert events.status_code == 200
    assert '"status": "CANCELLED"' in events.text
