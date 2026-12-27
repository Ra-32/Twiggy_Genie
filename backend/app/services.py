import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Cart, CartItem, Confirmation, Dish, Order, OrderItem, OrderStatus, Restaurant, User

CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090), "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}
STATUS_STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def time_of_day_picks(db: Session, user: User, limit: int = 6) -> dict:
    local_hour = datetime.now(ZoneInfo("Asia/Kolkata")).hour
    if 5 <= local_hour < 11:
        moment, keywords = "breakfast", ("dosa", "idli", "upma", "poha", "pancake", "toast")
    elif 11 <= local_hour < 16:
        moment, keywords = "lunch", ("thali", "biryani", "meal", "rice", "curry", "wrap")
    elif 16 <= local_hour < 19:
        moment, keywords = "snack time", ("chaat", "snack", "samosa", "fries", "sandwich", "roll")
    else:
        moment, keywords = "dinner", ("biryani", "dosa", "curry", "noodles", "pizza", "thali")
    restaurants = db.scalars(select(Restaurant).where(Restaurant.city == user.city, Restaurant.is_open.is_(True))).all()
    choices = []
    for restaurant in restaurants:
        for dish in restaurant.dishes:
            if not safe_for_user(user, dish) or dish.price > user.budget:
                continue
            eta = dish.prep_minutes + travel_minutes(user, restaurant)
            if any(word in dish.name.lower() for word in keywords):
                choices.append((dish.rating, -eta, restaurant, dish, eta))
    choices.sort(key=lambda x: (-x[0], x[1]))
    return {"moment": moment, "city": user.city, "suggestions": [
        {"restaurant_id": r.id, "restaurant_name": r.name, "cuisine": r.cuisine,
         "dish": dish_dict(d, user, r), "delivery_eta_minutes": eta}
        for _, _, r, d, eta in choices[:limit]]}


def usual_pick(db: Session, user: User) -> dict | None:
    """Find a safe, available dish this user has ordered most often."""
    orders = db.scalars(select(Order).where(Order.user_id == user.id, Order.status != "CANCELLED")
                        .order_by(Order.created_at.desc()).limit(30)).all()
    counts: dict[str, int] = {}
    for order in orders:
        for item in order.items:
            counts[item.dish_id] = counts.get(item.dish_id, 0) + item.quantity
    for dish_id, count in sorted(counts.items(), key=lambda pair: -pair[1]):
        dish = db.get(Dish, dish_id)
        restaurant = db.get(Restaurant, dish.restaurant_id) if dish else None
        if dish and restaurant and restaurant.city == user.city and restaurant.is_open and safe_for_user(user, dish) and dish.price <= user.budget:
            return {"restaurant_id": restaurant.id, "restaurant_name": restaurant.name,
                    "dish": dish_dict(dish, user, restaurant), "times_ordered": count}
    return None


class RuleError(Exception):
    def __init__(self, message: str, code: str = "rule_violation"):
        self.message = message
        self.code = code
        super().__init__(message)


def safe_for_user(user: User, dish: Dish) -> bool:
    if user.diet == "veg" and dish.veg_type != "veg":
        return False
    if user.diet == "jain" and (dish.veg_type != "veg" or not dish.jain_friendly):
        return False
    if user.diet == "eggetarian" and dish.veg_type == "nonveg":
        return False
    return not bool(set(user.allergens or []) & set(dish.allergens or []))


def enforce_safe(user: User, dish: Dish) -> None:
    if not safe_for_user(user, dish):
        raise RuleError("Dish conflicts with your diet or allergens", "unsafe_dish")


def travel_minutes(user: User, restaurant: Restaurant) -> int:
    a, b = (user.lat, user.lng) if user.lat is not None and user.lng is not None else CITY_CENTERS[user.city]
    r1, r2 = math.radians(a), math.radians(restaurant.lat)
    dlat, dlng = r2-r1, math.radians(restaurant.lng-b)
    h = math.sin(dlat/2)**2 + math.cos(r1)*math.cos(r2)*math.sin(dlng/2)**2
    km = 6371 * 2 * math.asin(min(1, math.sqrt(h)))
    return math.ceil(5 + km / 25 * 60)


def dish_dict(dish: Dish, user: User | None = None, restaurant: Restaurant | None = None) -> dict:
    data = {k: getattr(dish, k) for k in (
        "id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
        "allergens", "price", "prep_minutes", "rating")}
    if user:
        data["safe_for_profile"] = safe_for_user(user, dish)
        if restaurant:
            data["delivery_eta_minutes"] = dish.prep_minutes + travel_minutes(user, restaurant)
    return data


def search_restaurants(db: Session, user: User, query: str = "", cuisine: str | None = None,
                       max_price: int | None = None, min_rating: float | None = None,
                       max_eta_minutes: int | None = None, veg_only: bool = False) -> list[dict]:
    rows = db.scalars(select(Restaurant).where(Restaurant.city == user.city, Restaurant.is_open.is_(True))).all()
    results = []
    for r in rows:
        if cuisine and cuisine.lower() not in r.cuisine.lower():
            continue
        if min_rating is not None and r.rating < min_rating:
            continue
        if query and query.lower() not in (r.name + " " + r.cuisine).lower() and not any(query.lower() in d.name.lower() for d in r.dishes):
            continue
        price_limit = min(max_price, user.budget) if max_price is not None else user.budget
        eligible = [d for d in r.dishes if safe_for_user(user, d)
                    and (not veg_only or d.veg_type == "veg")
                    and d.price <= price_limit
                    and (max_eta_minutes is None or d.prep_minutes + travel_minutes(user, r) <= max_eta_minutes)]
        if not eligible:
            continue
        results.append({"id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine,
                        "description": r.description, "rating": r.rating, "is_open": r.is_open,
                        "price_band": r.price_band, "min_price": min(d.price for d in eligible),
                        "min_delivery_eta_minutes": min(d.prep_minutes + travel_minutes(user, r) for d in eligible),
                        "matching_dishes": len(eligible)})
    return sorted(results, key=lambda x: (-x["rating"], x["min_delivery_eta_minutes"]))


def get_menu(db: Session, user: User, restaurant_id: str) -> dict:
    r = db.get(Restaurant, restaurant_id)
    if not r or r.city != user.city:
        raise RuleError("Restaurant not found in your city", "not_found")
    return {"restaurant": {"id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine,
                            "description": r.description, "rating": r.rating, "is_open": r.is_open},
            "dishes": [dish_dict(d, user, r) for d in r.dishes]}


def cart_for_user(db: Session, user: User, lock: bool = False) -> Cart:
    stmt = select(Cart).where(Cart.user_id == user.id)
    if lock:
        stmt = stmt.with_for_update()
    cart = db.scalar(stmt)
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def cart_view(db: Session, user: User) -> dict:
    cart = cart_for_user(db, user)
    lines = []
    r = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    for item in cart.items:
        d = db.get(Dish, item.dish_id)
        lines.append({"dish_id": d.id, "name": d.name, "quantity": item.quantity,
                      "unit_price": d.price, "line_total": d.price * item.quantity,
                      "safe_for_profile": safe_for_user(user, d), "prep_minutes": d.prep_minutes})
    return {"restaurant_id": cart.restaurant_id, "restaurant_name": r.name if r else None,
            "version": cart.version, "items": lines, "total": sum(x["line_total"] for x in lines),
            "delivery_eta_minutes": max((x["prep_minutes"] for x in lines), default=0) + travel_minutes(user, r) if r and lines else None,
            "budget": user.budget}


def set_cart_item(db: Session, user: User, dish_id: str, quantity: int,
                  max_total: int | None = None, max_eta_minutes: int | None = None) -> dict:
    if not 0 <= quantity <= 20:
        raise RuleError("Quantity must be from 0 to 20", "invalid_quantity")
    dish = db.get(Dish, dish_id)
    if not dish:
        raise RuleError("Dish not found", "not_found")
    r = db.get(Restaurant, dish.restaurant_id)
    if r.city != user.city or not r.is_open:
        raise RuleError("Restaurant is closed or outside your city", "restaurant_unavailable")
    if quantity:
        enforce_safe(user, dish)
    cart = cart_for_user(db, user, lock=True)
    if cart.restaurant_id and cart.restaurant_id != r.id and cart.items and quantity:
        raise RuleError("Cart can contain dishes from one restaurant only", "different_restaurant")
    item = next((x for x in cart.items if x.dish_id == dish_id), None)
    if item and quantity == 0:
        db.delete(item)
        cart.items.remove(item)
    elif item:
        item.quantity = quantity
    elif quantity:
        cart.items.append(CartItem(dish_id=dish_id, quantity=quantity))
    if cart.items:
        cart.restaurant_id = cart.items[0].dish_id and db.get(Dish, cart.items[0].dish_id).restaurant_id
    else:
        cart.restaurant_id = None
    cart.version += 1
    db.flush()
    result = cart_view(db, user)
    if result["total"] > user.budget:
        db.rollback()
        raise RuleError(f"Cart exceeds your ₹{user.budget} budget", "over_budget")
    if max_total is not None and result["total"] > max_total:
        db.rollback()
        raise RuleError(f"Cart exceeds the requested ₹{max_total} limit", "over_requested_limit")
    if max_eta_minutes is not None and result["delivery_eta_minutes"] and result["delivery_eta_minutes"] > max_eta_minutes:
        db.rollback()
        raise RuleError(f"Estimated delivery exceeds {max_eta_minutes} minutes", "eta_exceeded")
    db.commit()
    return result


def preview_order(db: Session, user: User, high_value_approved: bool = False,
                  max_eta_minutes: int | None = None, max_total: int | None = None) -> dict:
    cart = cart_for_user(db, user, lock=True)
    view = cart_view(db, user)
    if not view["items"]:
        raise RuleError("Cart is empty", "empty_cart")
    r = db.get(Restaurant, cart.restaurant_id)
    if not r.is_open:
        raise RuleError("Restaurant is closed", "restaurant_closed")
    for line in view["items"]:
        enforce_safe(user, db.get(Dish, line["dish_id"]))
    if view["total"] > user.budget:
        raise RuleError("Cart exceeds budget", "over_budget")
    if max_total is not None and view["total"] > max_total:
        raise RuleError("Cart exceeds requested limit", "over_requested_limit")
    if max_eta_minutes is not None and view["delivery_eta_minutes"] > max_eta_minutes:
        raise RuleError("Estimated delivery exceeds requested time", "eta_exceeded")
    if view["total"] > 2000 and not high_value_approved:
        return {**view, "requires_extra_approval": True, "confirmation_id": None}
    confirmation = Confirmation(user_id=user.id, cart_version=cart.version,
                                snapshot={"restaurant_id": cart.restaurant_id, "items": view["items"]},
                                total=view["total"], expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
                                high_value_approved=high_value_approved)
    db.add(confirmation)
    db.commit()
    return {**view, "requires_extra_approval": False, "confirmation_id": confirmation.id,
            "expires_at": confirmation.expires_at.isoformat()}


def place_order(db: Session, user: User, confirmation_id: str) -> dict:
    confirmation = db.scalar(select(Confirmation).where(Confirmation.id == confirmation_id,
                          Confirmation.user_id == user.id).with_for_update())
    if not confirmation or confirmation.used_at or confirmation.expires_at < datetime.now(timezone.utc):
        raise RuleError("Confirmation is invalid, used or expired", "invalid_confirmation")
    cart = cart_for_user(db, user, lock=True)
    view = cart_view(db, user)
    if (cart.version != confirmation.cart_version or view["total"] != confirmation.total or
            {"restaurant_id": cart.restaurant_id, "items": view["items"]} != confirmation.snapshot):
        raise RuleError("Cart changed after preview; preview it again", "cart_changed")
    r = db.get(Restaurant, cart.restaurant_id)
    if not r or not r.is_open:
        raise RuleError("Restaurant is closed", "restaurant_closed")
    if view["total"] > user.budget or (view["total"] > 2000 and not confirmation.high_value_approved):
        raise RuleError("Budget approval required", "approval_required")
    for line in view["items"]:
        enforce_safe(user, db.get(Dish, line["dish_id"]))
    order = Order(user_id=user.id, restaurant_id=r.id, total=view["total"], status="PLACED")
    db.add(order)
    db.flush()
    for line in view["items"]:
        db.add(OrderItem(order_id=order.id, dish_id=line["dish_id"], name=line["name"],
                         price=line["unit_price"], quantity=line["quantity"]))
    db.add(OrderStatus(order_id=order.id, status="PLACED"))
    confirmation.used_at = datetime.now(timezone.utc)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    cart.version += 1
    db.commit()
    return {"order_id": order.id, "status": order.status, "total": order.total}


def order_view(db: Session, user: User, order_id: str) -> dict:
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if not order:
        raise RuleError("Order not found", "not_found")
    return {"order_id": order.id, "status": order.status, "total": order.total,
            "restaurant_id": order.restaurant_id, "restaurant_name": db.get(Restaurant, order.restaurant_id).name,
            "created_at": order.created_at.isoformat(),
            "items": [{"dish_id": x.dish_id, "name": x.name, "price": x.price, "quantity": x.quantity} for x in order.items],
            "history": [{"status": x.status, "at": x.at.isoformat()} for x in sorted(order.history, key=lambda x: x.at)]}


def cancel_order(db: Session, user: User, order_id: str) -> dict:
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id).with_for_update())
    if not order:
        raise RuleError("Order not found", "not_found")
    if order.status not in {"PLACED", "ACCEPTED"}:
        raise RuleError("Order can no longer be cancelled", "cannot_cancel")
    order.status = "CANCELLED"
    db.add(OrderStatus(order_id=order.id, status="CANCELLED"))
    db.commit()
    return order_view(db, user, order_id)


def simulate_orders(db: Session) -> int:
    count = 0
    for order in db.scalars(select(Order).where(Order.status.in_(STATUS_STEPS[:-1]))):
        age = (datetime.now(timezone.utc) - order.created_at).total_seconds() / 60
        target = STATUS_STEPS[min(4, int(age // 2))]
        if STATUS_STEPS.index(target) > STATUS_STEPS.index(order.status):
            for status in STATUS_STEPS[STATUS_STEPS.index(order.status)+1:STATUS_STEPS.index(target)+1]:
                db.add(OrderStatus(order_id=order.id, status=status))
            order.status = target
            count += 1
    db.commit()
    return count
