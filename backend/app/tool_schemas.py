from pydantic import BaseModel


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    is_open: bool
    price_band: int
    min_price: int
    min_delivery_eta_minutes: int
    matching_dishes: int


class RestaurantDetails(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    is_open: bool


class DishDetails(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    safe_for_profile: bool
    delivery_eta_minutes: int


class MenuResult(BaseModel):
    restaurant: RestaurantDetails
    dishes: list[DishDetails]


class CartLine(BaseModel):
    dish_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int
    safe_for_profile: bool
    prep_minutes: int


class CartResult(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    version: int
    items: list[CartLine]
    total: int
    delivery_eta_minutes: int | None
    budget: int


class PreviewResult(CartResult):
    requires_extra_approval: bool
    confirmation_id: str | None
    expires_at: str | None = None


class PlacedResult(BaseModel):
    order_id: str
    status: str
    total: int


class OrderLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int


class StatusEntry(BaseModel):
    status: str
    at: str


class OrderResult(BaseModel):
    order_id: str
    status: str
    total: int
    restaurant_id: str
    items: list[OrderLine]
    history: list[StatusEntry]
