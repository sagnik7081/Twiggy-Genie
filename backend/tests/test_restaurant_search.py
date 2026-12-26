
"""Integration tests for authenticated restaurant search."""

from decimal import Decimal

from app.api.restaurants import search_restaurants
from app.db.models import Dish, Restaurant, User
from app.services.delivery import delivery_eta_minutes


def make_user(db, diet="veg", allergens=None):
    """Create a test user with fixed Bengaluru delivery coordinates."""

    user = User(
        city="Bengaluru",
        diet=diet,
        allergens=allergens or [],
        default_budget=Decimal("500.00"),
        delivery_lat=12.9716,
        delivery_lng=77.5946,
    )

    db.add(user)
    db.flush()
    return user


def make_restaurant(
    db,
    restaurant_id,
    name,
    cuisine="Street Food",
    is_open=True,
    lat=12.9716,
    lng=77.5946,
):
    """Create a restaurant for testing."""

    restaurant = Restaurant(
        id=restaurant_id,
        name=name,
        city="Bengaluru",
        cuisine=cuisine,
        description="Test restaurant",
        lat=lat,
        lng=lng,
        rating=4.2,
        open_hours="10:00-23:00",
        is_open=is_open,
        price_band=2,
    )

    db.add(restaurant)
    db.flush()
    return restaurant


def make_dish(
    db,
    dish_id,
    restaurant_id,
    name,
    price=Decimal("100.00"),
    veg_type="veg",
    allergens=None,
    prep_minutes=10,
):
    """Create a menu dish for testing."""

    dish = Dish(
        id=dish_id,
        restaurant_id=restaurant_id,
        name=name,
        veg_type=veg_type,
        jain_friendly=True,
        spice_level=2,
        allergens=allergens or [],
        price=price,
        prep_minutes=prep_minutes,
        rating=4.0,
    )

    db.add(dish)
    db.flush()
    return dish


def run_search(user, db, **overrides):
    """Call the endpoint directly with explicit parameter defaults."""

    params = {
        "cuisine": None,
        "query": None,
        "dish_query": None,
        "min_rating": 0.0,
        "max_dish_price": None,
        "max_eta_minutes": None,
        "veg_only": False,
        "limit": 20,
        "offset": 0,
    }

    params.update(overrides)

    return search_restaurants(
        user=user,
        db=db,
        **params,
    )


def test_search_returns_only_open_diet_compatible_restaurants(db_session):
    user = make_user(db_session)

    make_restaurant(db_session, "R001", "Veg Restaurant")
    make_restaurant(db_session, "R002", "Nonveg Restaurant")
    make_restaurant(
        db_session, "R003", "Closed Restaurant", is_open=False
    )

    make_dish(
        db_session, "D0001", "R001", "Paneer Roll",
        veg_type="veg",
    )
    make_dish(
        db_session, "D0002", "R002", "Chicken Roll",
        veg_type="nonveg",
    )
    make_dish(
        db_session, "D0003", "R003", "Veg Sandwich",
        veg_type="veg",
    )

    response = run_search(user, db_session)

    assert response.total == 1
    assert [r.id for r in response.restaurants] == ["R001"]


def test_search_excludes_user_allergens(db_session):
    user = make_user(
        db_session,
        allergens=["peanut"],
    )

    make_restaurant(db_session, "R004", "Allergen Test Cafe")

    make_dish(
        db_session, "D0004", "R004", "Peanut Chikki",
        allergens=["peanut"],
        price=Decimal("50.00"),
    )
    make_dish(
        db_session, "D0005", "R004", "Plain Sweet",
        allergens=["dairy"],
        price=Decimal("80.00"),
    )

    response = run_search(user, db_session)

    assert response.total == 1

    restaurant = response.restaurants[0]

    assert restaurant.matching_dishes_count == 1
    assert restaurant.lowest_matching_dish_price == Decimal("80.00")


def test_max_dish_price_filters_dishes_before_aggregation(db_session):
    user = make_user(db_session)

    make_restaurant(db_session, "R005", "Budget Cafe")

    make_dish(
        db_session, "D0006", "R005", "Budget Dish",
        price=Decimal("80.00"),
    )
    make_dish(
        db_session, "D0007", "R005", "Expensive Dish",
        price=Decimal("150.00"),
    )

    response = run_search(
        user,
        db_session,
        max_dish_price=Decimal("100.00"),
    )

    assert response.total == 1

    restaurant = response.restaurants[0]

    assert restaurant.matching_dishes_count == 1
    assert restaurant.lowest_matching_dish_price == Decimal("80.00")


def test_veg_only_excludes_egg_dishes_for_eggetarian_user(db_session):
    user = make_user(db_session, diet="eggetarian")

    make_restaurant(db_session, "R006", "Mixed Food Cafe")

    make_dish(
        db_session, "D0008", "R006", "Veg Sandwich",
        veg_type="veg",
    )
    make_dish(
        db_session, "D0009", "R006", "Egg Sandwich",
        veg_type="egg",
    )

    response = run_search(
        user,
        db_session,
        veg_only=True,
    )

    assert response.total == 1
    assert response.restaurants[0].matching_dishes_count == 1


def test_cuisine_filter_is_case_insensitive(db_session):
    user = make_user(db_session)

    make_restaurant(
        db_session, "R007", "Dessert Cafe",
        cuisine="Desserts",
    )
    make_restaurant(
        db_session, "R008", "South Indian Cafe",
        cuisine="South Indian",
    )

    make_dish(db_session, "D0010", "R007", "Fruit Custard")
    make_dish(db_session, "D0011", "R008", "Idli")

    response = run_search(
        user,
        db_session,
        cuisine="desserts",
    )

    assert response.total == 1
    assert response.restaurants[0].id == "R007"


def test_max_eta_filters_slow_restaurants(db_session):
    user = make_user(db_session)

    make_restaurant(db_session, "R009", "Fast Cafe")
    make_restaurant(db_session, "R010", "Slow Cafe")

    make_dish(
        db_session, "D0012", "R009", "Fast Dish",
        prep_minutes=10,
    )
    make_dish(
        db_session, "D0013", "R010", "Slow Dish",
        prep_minutes=90,
    )

    fast_eta = delivery_eta_minutes(10, 0.0)

    response = run_search(
        user,
        db_session,
        max_eta_minutes=fast_eta,
    )

    assert response.total == 1
    assert response.restaurants[0].id == "R009"



def test_dish_query_matches_dish_names_case_insensitively(db_session):
    user = make_user(db_session, diet="nonveg")

    make_restaurant(db_session, "R011", "Biryani House")
    make_restaurant(db_session, "R012", "Rice Corner")

    make_dish(
        db_session,
        "D0014",
        "R011",
        "Chicken Biryani",
        veg_type="nonveg",
    )
    make_dish(
        db_session,
        "D0015",
        "R012",
        "Chicken Fried Rice",
        veg_type="nonveg",
    )

    response = run_search(
        user,
        db_session,
        dish_query="CHICKEN BIRYANI",
    )

    assert response.total == 1
    assert response.restaurants[0].id == "R011"
    assert response.restaurants[0].matching_dishes_count == 1


def test_dish_query_respects_diet_and_allergens(db_session):
    user = make_user(
        db_session,
        diet="veg",
        allergens=["soy"],
    )

    make_restaurant(db_session, "R013", "Veg Biryani House")

    make_dish(
        db_session,
        "D0016",
        "R013",
        "Paneer Biryani",
        allergens=["dairy"],
        veg_type="veg",
    )
    make_dish(
        db_session,
        "D0017",
        "R013",
        "Soy Paneer Biryani",
        allergens=["soy"],
        veg_type="veg",
    )
    make_dish(
        db_session,
        "D0018",
        "R013",
        "Chicken Biryani",
        veg_type="nonveg",
    )

    response = run_search(
        user,
        db_session,
        dish_query="biryani",
    )

    assert response.total == 1
    assert response.restaurants[0].matching_dishes_count == 1


def test_dish_query_combines_with_max_dish_price(db_session):
    user = make_user(db_session, diet="nonveg")

    make_restaurant(db_session, "R014", "Dessert House")

    make_dish(
        db_session,
        "D0019",
        "R014",
        "Gulab Jamun Regular",
        price=Decimal("80.00"),
    )
    make_dish(
        db_session,
        "D0020",
        "R014",
        "Gulab Jamun Family Pack",
        price=Decimal("180.00"),
    )

    response = run_search(
        user,
        db_session,
        dish_query="gulab jamun",
        max_dish_price=Decimal("100.00"),
    )

    assert response.total == 1
    assert response.restaurants[0].matching_dishes_count == 1
    assert (
        response.restaurants[0].lowest_matching_dish_price
        == Decimal("80.00")
    )


def test_tree_nut_profile_does_not_match_peanut_label(db_session):
    user = make_user(
        db_session,
        diet="veg",
        allergens=["tree_nut"],
    )

    make_restaurant(db_session, "R015", "Chikki House")

    make_dish(
        db_session,
        "D0021",
        "R015",
        "Peanut Chikki",
        allergens=["peanut"],
    )

    response = run_search(user, db_session)

    assert response.total == 1
    assert response.restaurants[0].matching_dishes_count == 1