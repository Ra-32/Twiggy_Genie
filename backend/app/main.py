import asyncio
import json
import logging
import os
import secrets
import httpx
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import DIETS, current_user, hasher, issue_token
from .database import SessionLocal, get_db
from .models import User, GroupOrder, GroupItem, Dish, Restaurant, CartItem, Order
from . import services
from .mcp_server import mcp
from .database import SessionLocal
from .auth import user_for_token
from .agent import respond
from mcp.server.transport_security import TransportSecuritySettings


async def order_simulator():
    while True:
        await asyncio.sleep(15)
        with SessionLocal() as db:
            services.simulate_orders(db)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(order_simulator())
    try:
        async with mcp.session_manager.run():
            yield
    finally:
        task.cancel()


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
frontend_origins = ["http://localhost:5173", "http://127.0.0.1:5173",
                    "http://localhost:8080", "http://127.0.0.1:8080"]
if os.getenv("FRONTEND_ORIGIN"):
    frontend_origins.append(os.environ["FRONTEND_ORIGIN"].rstrip("/"))
app.add_middleware(CORSMiddleware, allow_origins=frontend_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


class MCPBearerAuth:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/mcp"):
            headers = dict(scope.get("headers", []))
            value = headers.get(b"authorization", b"").decode("ascii", errors="ignore")
            with SessionLocal() as db:
                valid = value.lower().startswith("bearer ") and user_for_token(db, value[7:].strip()) is not None
            if not valid:
                from starlette.responses import JSONResponse
                await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
                return
        await self.inner(scope, receive, send)


app.add_middleware(MCPBearerAuth)


class Profile(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=1)
    address: str | None = Field(default=None, max_length=500)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("diet")
    @classmethod
    def normalize_diet(cls, value: str):
        return value.strip().lower()

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, value: list[str]):
        return sorted(set(x.strip().lower() for x in value if x.strip()))


class Signup(Profile):
    email: str
    password: str = Field(min_length=8)


class Login(BaseModel):
    email: str
    password: str


class CartChange(BaseModel):
    dish_id: str
    quantity: int = Field(ge=0, le=20)
    max_total: int | None = Field(default=None, ge=1)
    max_eta_minutes: int | None = Field(default=None, ge=1)


class PreviewInput(BaseModel):
    high_value_approved: bool = False
    max_eta_minutes: int | None = Field(default=None, ge=1)
    max_total: int | None = Field(default=None, ge=1)


class PlaceInput(BaseModel):
    confirmation_id: str


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class GroupContribution(BaseModel):
    guest_name: str = Field(min_length=1, max_length=80)
    dish_id: str
    quantity: int = Field(ge=1, le=10)


class GroupCreate(BaseModel):
    restaurant_id: str


@app.exception_handler(services.RuleError)
async def rule_error_handler(_, exc: services.RuleError):
    from fastapi.responses import JSONResponse
    status = 404 if exc.code == "not_found" else 400
    return JSONResponse(status_code=status, content={"error": exc.code, "detail": exc.message})


def validate_profile(profile: Profile):
    if profile.diet not in DIETS:
        raise HTTPException(status_code=422, detail="Invalid diet")
    if profile.city not in services.CITY_CENTERS:
        raise HTTPException(status_code=422, detail="Unsupported city")
    if (profile.lat is None) != (profile.lng is None):
        raise HTTPException(status_code=422, detail="Provide both lat and lng")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/eval/token")
def eval_token(profile: Profile, db: Session = Depends(get_db)):
    validate_profile(profile)
    user = User(**profile.model_dump())
    db.add(user)
    db.flush()
    return {"token": issue_token(db, user)}


@app.post("/api/auth/signup")
def signup(data: Signup, db: Session = Depends(get_db)):
    validate_profile(data)
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(status_code=409, detail="Email already registered")
    values = data.model_dump(exclude={"password", "email"})
    user = User(**values, email=data.email.lower(), password_hash=hasher.hash(data.password))
    db.add(user)
    db.flush()
    return {"token": issue_token(db, user)}


@app.post("/api/auth/login")
def login(data: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not user.password_hash:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    try:
        hasher.verify(user.password_hash, data.password)
    except VerifyMismatchError:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"token": issue_token(db, user)}


@app.get("/api/profile")
def profile(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "diet": user.diet, "allergens": user.allergens,
            "city": user.city, "budget": user.budget, "address": user.address, "lat": user.lat, "lng": user.lng}


@app.put("/api/profile")
def update_profile(data: Profile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    validate_profile(data)
    active = db.get(User, user.id)
    cart = services.cart_for_user(db, active, lock=True)
    reset_cart = any(getattr(active, key) != getattr(data, key) for key in ("city", "diet", "allergens"))
    if not reset_cart and services.cart_view(db, active)["total"] > data.budget:
        raise HTTPException(400, "New budget is below your current cart total")
    if reset_cart:
        for item in list(cart.items):
            db.delete(item)
            cart.items.remove(item)
        cart.restaurant_id = None
    if data.model_dump() != {key: getattr(active, key) for key in data.model_dump()}:
        cart.version += 1  # Any profile edit invalidates an earlier order preview.
    for key, value in data.model_dump().items():
        setattr(active, key, value)
    db.commit()
    return profile(active)


@app.post("/api/chat")
async def chat(data: ChatInput, user: User = Depends(current_user), authorization: str = Header()):
    from fastapi.responses import StreamingResponse

    async def events():
        try:
            async for name, payload in respond(user, authorization[7:].strip(), data.message):
                yield f"event: {name}\ndata: {json.dumps(payload)}\n\n"
        except Exception as exc:
            logging.getLogger(__name__).warning("Genie chat failed: %s", type(exc).__name__)
            yield f"event: error\ndata: {json.dumps({'detail': 'Genie is temporarily unavailable. Please try again.'})}\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/api/restaurants")
def restaurants(query: str = "", cuisine: str | None = None, max_price: int | None = None,
                min_rating: float | None = None, max_eta_minutes: int | None = None, veg_only: bool = False,
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.search_restaurants(db, user, query, cuisine, max_price, min_rating, max_eta_minutes, veg_only)


@app.get("/api/recommendations/time-of-day")
def time_recommendations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.time_of_day_picks(db, user)


@app.get("/api/recommendations/usual")
def usual_recommendation(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"suggestion": services.usual_pick(db, user)}


@app.get("/api/recommendations/weather")
async def weather_recommendations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    lat, lng = services.CITY_CENTERS[user.city]
    try:
        async with httpx.AsyncClient(timeout=4) as client:
            response = await client.get("https://api.open-meteo.com/v1/forecast",
                params={"latitude": lat, "longitude": lng, "current": "temperature_2m,precipitation,weather_code"})
            response.raise_for_status()
            current = response.json()["current"]
    except (httpx.HTTPError, KeyError, ValueError):
        return {"available": False, "message": "Weather suggestions are temporarily unavailable."}
    code = current.get("weather_code", 0); rain = current.get("precipitation", 0) > 0 or code in {51,53,55,61,63,65,80,81,82}
    temp = current.get("temperature_2m", 25)
    moment = "rainy day comfort food" if rain else "cool day warm picks" if temp < 20 else "sunny day light bites" if temp > 32 else "weather-friendly picks"
    keywords = ("soup", "noodles", "chai", "pakora", "biryani") if rain else ("salad", "juice", "lassi", "fruit", "chaat") if temp > 32 else ("soup", "tea", "coffee", "dosa")
    picks = services.time_of_day_picks(db, user, limit=20)["suggestions"]
    picks.sort(key=lambda x: (not any(word in x["dish"]["name"].lower() for word in keywords), -x["dish"]["rating"]))
    return {"available": True, "moment": moment, "temperature_c": temp,
            "suggestions": picks[:4]}


def group_view(group: GroupOrder, db: Session):
    lines = []
    total = 0
    for item in group.items:
        dish = db.get(Dish, item.dish_id)
        lines.append({"dish_id": dish.id, "name": dish.name, "price": dish.price,
                      "quantity": item.quantity, "guest_name": item.guest_name})
        total += dish.price * item.quantity
    return {"invite_code": group.invite_code, "status": group.status,
            "restaurant_id": group.restaurant_id, "items": lines, "total": total}


@app.post("/api/groups")
def create_group(data: GroupCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    restaurant = db.get(Restaurant, data.restaurant_id)
    if not restaurant or restaurant.city != user.city or not restaurant.is_open:
        raise HTTPException(400, "Choose an open restaurant in your city")
    group = GroupOrder(invite_code=secrets.token_urlsafe(18), owner_id=user.id, restaurant_id=restaurant.id)
    db.add(group); db.commit(); db.refresh(group)
    return group_view(group, db)


@app.get("/api/groups/{invite_code}")
def read_group(invite_code: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = db.scalar(select(GroupOrder).where(GroupOrder.invite_code == invite_code))
    if not group:
        raise HTTPException(404, "Group link is invalid")
    return {**group_view(group, db), "is_owner": group.owner_id == user.id}


@app.post("/api/groups/{invite_code}/items")
def contribute_group(invite_code: str, data: GroupContribution, guest: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    group = db.scalar(select(GroupOrder).where(GroupOrder.invite_code == invite_code).with_for_update())
    if not group or group.status != "OPEN": raise HTTPException(404, "Group link is invalid or closed")
    owner = db.get(User, group.owner_id); dish = db.get(Dish, data.dish_id)
    if not dish: raise HTTPException(404, "Dish not found")
    restaurant = db.get(Restaurant, dish.restaurant_id)
    if restaurant.city != owner.city or not restaurant.is_open: raise HTTPException(400, "Restaurant unavailable")
    if guest.city != owner.city: raise HTTPException(400, "Guest must order in the group's city")
    services.enforce_safe(guest, dish); services.enforce_safe(owner, dish)
    if group.restaurant_id and group.restaurant_id != restaurant.id: raise HTTPException(400, "Group order uses one restaurant")
    group.restaurant_id = restaurant.id
    group.items.append(GroupItem(dish_id=dish.id, quantity=data.quantity, guest_name=data.guest_name,
                                 diet=guest.diet, allergens=guest.allergens))
    db.commit()
    return group_view(group, db)


@app.post("/api/groups/{invite_code}/checkout")
def checkout_group(invite_code: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    group = db.scalar(select(GroupOrder).where(GroupOrder.invite_code == invite_code,
                         GroupOrder.owner_id == user.id).with_for_update())
    if not group or group.status != "OPEN": raise HTTPException(404, "Open group not found")
    view = group_view(group, db)
    if not view["items"]: raise HTTPException(400, "Group order is empty")
    restaurant = db.get(Restaurant, group.restaurant_id)
    if not restaurant or restaurant.city != user.city or not restaurant.is_open:
        raise HTTPException(400, "Restaurant unavailable in your current city")
    cart = services.cart_for_user(db, user, lock=True)
    if cart.items and cart.restaurant_id != group.restaurant_id: raise HTTPException(400, "Clear your other restaurant cart first")
    quantities = {item.dish_id: item.quantity for item in cart.items}
    for line in view["items"]:
        dish = db.get(Dish, line["dish_id"]); services.enforce_safe(user, dish)
        quantities[dish.id] = quantities.get(dish.id, 0) + line["quantity"]
    if any(q > 20 for q in quantities.values()): raise HTTPException(400, "Dish quantity exceeds 20")
    if sum(db.get(Dish, dish_id).price * q for dish_id, q in quantities.items()) > user.budget:
        raise HTTPException(400, "Combined cart exceeds owner's budget")
    existing = {item.dish_id: item for item in cart.items}
    for dish_id, quantity in quantities.items():
        if dish_id in existing: existing[dish_id].quantity = quantity
        else: cart.items.append(CartItem(dish_id=dish_id, quantity=quantity))
    cart.restaurant_id = group.restaurant_id; cart.version += 1
    group.status = "CHECKOUT"
    db.commit()
    return {"cart": services.cart_view(db, user), "message": "Review and confirm in your personal cart."}


@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.get_menu(db, user, restaurant_id)


@app.get("/api/cart")
def cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.cart_view(db, user)


@app.put("/api/cart/items")
def cart_item(data: CartChange, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.set_cart_item(db, user, data.dish_id, data.quantity, data.max_total, data.max_eta_minutes)


@app.post("/api/orders/preview")
def preview(data: PreviewInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.preview_order(db, user, data.high_value_approved, data.max_eta_minutes, data.max_total)


@app.post("/api/orders")
def place(data: PlaceInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.place_order(db, user, data.confirmation_id)


@app.get("/api/orders")
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    services.simulate_orders(db)
    rows = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(10)).all()
    return [services.order_view(db, user, order.id) for order in rows]


@app.get("/api/orders/{order_id}")
def track(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    services.simulate_orders(db)
    return services.order_view(db, user, order_id)


@app.get("/api/orders/{order_id}/events")
async def order_events(order_id: str, user: User = Depends(current_user)):
    from fastapi.responses import StreamingResponse
    with SessionLocal() as db:
        services.order_view(db, user, order_id)  # Reject another user's order before opening a stream.

    async def stream():
        previous = None
        for _ in range(180):
            with SessionLocal() as db:
                services.simulate_orders(db)
                order = services.order_view(db, user, order_id)
            if order["status"] != previous:
                previous = order["status"]
                yield f"event: status\ndata: {json.dumps(order)}\n\n"
            if previous in {"DELIVERED", "CANCELLED"}:
                break
            await asyncio.sleep(5)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/orders/{order_id}/cancel")
def cancel(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return services.cancel_order(db, user, order_id)


hosts = ["127.0.0.1:*", "localhost:*"] + [x.strip() for x in os.getenv("MCP_ALLOWED_HOSTS", "").split(",") if x.strip()]
origins = ["http://127.0.0.1:*", "http://localhost:*"] + [x.strip() for x in os.getenv("MCP_ALLOWED_ORIGINS", "").split(",") if x.strip()]
app.mount("/", mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                       transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins)))
