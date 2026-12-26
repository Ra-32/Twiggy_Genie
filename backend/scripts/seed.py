import json
import sys
from pathlib import Path

from sqlalchemy import select, func

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal
from app.models import Dish, Restaurant


def main():
    folder = Path(__file__).resolve().parents[2] / "data/raw/twiggy_genie_v1"
    restaurants = json.loads((folder / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((folder / "dishes.json").read_text(encoding="utf-8"))
    assert len(restaurants) == 120 and len(dishes) == 3000
    assert len({x["id"] for x in restaurants}) == 120
    assert len({x["id"] for x in dishes}) == 3000
    ids = {x["id"] for x in restaurants}
    assert all(d["restaurant_id"] in ids for d in dishes)
    with SessionLocal() as db:
        for row in restaurants:
            if db.get(Restaurant, row["id"]) is None:
                db.add(Restaurant(**row))
        db.flush()
        for row in dishes:
            if db.get(Dish, row["id"]) is None:
                db.add(Dish(**row))
        db.commit()
        print("restaurants:", db.scalar(select(func.count()).select_from(Restaurant)))
        print("dishes:", db.scalar(select(func.count()).select_from(Dish)))


if __name__ == "__main__":
    main()
