from mcp.server.mcpserver import MCPServer, Context
from mcp.server.mcpserver.exceptions import ToolError

from .auth import user_for_token
from .database import SessionLocal
from . import services
from .tool_schemas import RestaurantSummary, MenuResult, CartResult, PreviewResult, PlacedResult, OrderResult

mcp = MCPServer("Twiggy Genie", instructions="Food ordering tools. Always preview and get the user's explicit approval before placing an order.")


def user_from_context(db, ctx: Context):
    value = (ctx.headers or {}).get("authorization", "")
    if not value.lower().startswith("bearer "):
        raise ValueError("Bearer token required")
    user = user_for_token(db, value[7:].strip())
    if not user:
        raise ValueError("Invalid bearer token")
    return user


def safe_call(fn):
    try:
        return fn()
    except services.RuleError as exc:
        raise ToolError(f"{exc.code}: {exc.message}") from exc


@mcp.tool()
def search_restaurants(ctx: Context, query: str = "", cuisine: str | None = None,
                       max_price: int | None = None, min_rating: float | None = None,
                       max_eta_minutes: int | None = None, veg_only: bool = False) -> list[RestaurantSummary]:
    """Find open restaurants in the authenticated user's city with safe dishes matching filters."""
    with SessionLocal() as db:
        return safe_call(lambda: [RestaurantSummary.model_validate(x) for x in services.search_restaurants(
            db, user_from_context(db, ctx), query, cuisine, max_price, min_rating, max_eta_minutes, veg_only)])


@mcp.tool()
def get_menu(restaurant_id: str, ctx: Context) -> MenuResult:
    """Get a restaurant menu. Check safe_for_profile before suggesting a dish."""
    with SessionLocal() as db:
        return safe_call(lambda: MenuResult.model_validate(services.get_menu(db, user_from_context(db, ctx), restaurant_id)))


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int, ctx: Context, max_total: int | None = None,
                max_eta_minutes: int | None = None) -> CartResult:
    """Set the dish's cart quantity (0 removes it). Enforces diet, allergens, budget and restaurant availability."""
    with SessionLocal() as db:
        return safe_call(lambda: CartResult.model_validate(services.set_cart_item(
            db, user_from_context(db, ctx), dish_id, quantity, max_total, max_eta_minutes)))


@mcp.tool()
def view_cart(ctx: Context) -> CartResult:
    """See the authenticated user's current cart, total and delivery estimate."""
    with SessionLocal() as db:
        return safe_call(lambda: CartResult.model_validate(services.cart_view(db, user_from_context(db, ctx))))


@mcp.tool()
def preview_order(ctx: Context, max_eta_minutes: int | None = None,
                  max_total: int | None = None, high_value_approved: bool = False) -> PreviewResult:
    """Check the cart and create a short lived confirmation ID. Above ₹2,000, ask again before setting high_value_approved."""
    with SessionLocal() as db:
        return safe_call(lambda: PreviewResult.model_validate(services.preview_order(
            db, user_from_context(db, ctx), high_value_approved, max_eta_minutes, max_total)))


@mcp.tool()
def place_order(confirmation_id: str, ctx: Context) -> PlacedResult:
    """Place an order only after explicit user approval, using the current valid preview confirmation ID."""
    with SessionLocal() as db:
        return safe_call(lambda: PlacedResult.model_validate(services.place_order(db, user_from_context(db, ctx), confirmation_id)))


@mcp.tool()
def track_order(order_id: str, ctx: Context) -> OrderResult:
    """Track one of the authenticated user's orders and status history."""
    with SessionLocal() as db:
        user = user_from_context(db, ctx)
        services.simulate_orders(db)
        return safe_call(lambda: OrderResult.model_validate(services.order_view(db, user, order_id)))


@mcp.tool()
def cancel_order(order_id: str, ctx: Context) -> OrderResult:
    """Cancel one of the authenticated user's orders while its status allows cancellation."""
    with SessionLocal() as db:
        return safe_call(lambda: OrderResult.model_validate(services.cancel_order(db, user_from_context(db, ctx), order_id)))
