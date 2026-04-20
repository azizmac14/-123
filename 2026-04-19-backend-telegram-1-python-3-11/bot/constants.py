from datetime import date


POINTS = (
    {"name": "ТРК", "opened_at": date(2026, 4, 10), "monthly_rent": 17000.0},
    {"name": "Парк", "opened_at": date(2026, 4, 25), "monthly_rent": 30000.0},
)

DEFAULT_POINTS = tuple(point["name"] for point in POINTS)
POINT_CONFIGS = {point["name"]: point for point in POINTS}
EARLIEST_OPEN_DATE = min(point["opened_at"] for point in POINTS)

HOURLY_RATE = 150.0
BONUS_THRESHOLD = 10000.0
BONUS_RATE = 0.03

DUBAI_FILLING_PISTACHIO_KG = 1.0
DUBAI_FILLING_KATAIFI_KG = 0.5
DUBAI_FILLING_TOTAL_KG = DUBAI_FILLING_PISTACHIO_KG + DUBAI_FILLING_KATAIFI_KG
DUBAI_FILLING_PISTACHIO_SHARE = DUBAI_FILLING_PISTACHIO_KG / DUBAI_FILLING_TOTAL_KG
DUBAI_FILLING_KATAIFI_SHARE = DUBAI_FILLING_KATAIFI_KG / DUBAI_FILLING_TOTAL_KG
DUBAI_FILLING_PORTION_KG = 0.050

PAPER_TOWEL_SHEETS_PER_ROLL = 200.0
PAPER_TOWEL_SHEETS_PER_STRAWBERRY_CUP = 2.5
PAPER_TOWEL_ROLLS_PER_STRAWBERRY_CUP = (
    PAPER_TOWEL_SHEETS_PER_STRAWBERRY_CUP / PAPER_TOWEL_SHEETS_PER_ROLL
)

INGREDIENTS = (
    {"code": "strawberry", "name": "Клубника", "unit": "кг"},
    {"code": "banana", "name": "Банан", "unit": "кг"},
    {"code": "chocolate", "name": "Шоколад", "unit": "кг"},
    {"code": "pistachio_paste", "name": "Фисташковая паста", "unit": "кг"},
    {"code": "kataifi", "name": "Катаифи", "unit": "кг"},
    {"code": "tray_02", "name": "Тара 0.2", "unit": "шт"},
    {"code": "tray_03", "name": "Тара 0.3", "unit": "шт"},
    {"code": "napkins", "name": "Салфетки", "unit": "шт"},
    {"code": "forks", "name": "Вилочки", "unit": "шт"},
    {"code": "paper_towels", "name": "Бумажные полотенца", "unit": "рулон"},
)

SALE_PRODUCTS = (
    {
        "code": "dubai_chocolate",
        "name": "Дубайский шоколад",
        "price": 500.0,
        "recipe": {
            "strawberry": 0.170,
            "chocolate": 0.050,
            "tray_03": 1.0,
            "pistachio_paste": DUBAI_FILLING_PORTION_KG * DUBAI_FILLING_PISTACHIO_SHARE,
            "kataifi": DUBAI_FILLING_PORTION_KG * DUBAI_FILLING_KATAIFI_SHARE,
            "paper_towels": PAPER_TOWEL_ROLLS_PER_STRAWBERRY_CUP,
        },
    },
    {
        "code": "strawberry_banana_03",
        "name": "Клубника + банан 0.3",
        "price": 300.0,
        "recipe": {
            "strawberry": 0.070,
            "chocolate": 0.050,
            "tray_03": 1.0,
            "banana": 0.100,
            "paper_towels": PAPER_TOWEL_ROLLS_PER_STRAWBERRY_CUP,
        },
    },
    {
        "code": "standard_03",
        "name": "Стандарт 0.3",
        "price": 350.0,
        "recipe": {
            "strawberry": 0.170,
            "chocolate": 0.050,
            "tray_03": 1.0,
            "paper_towels": PAPER_TOWEL_ROLLS_PER_STRAWBERRY_CUP,
        },
    },
    {
        "code": "banana_03",
        "name": "Банан 0.3",
        "price": 250.0,
        "recipe": {
            "banana": 0.150,
            "chocolate": 0.050,
            "tray_03": 1.0,
        },
    },
    {
        "code": "standard_02",
        "name": "Стандарт 0.2",
        "price": 270.0,
        "recipe": {
            "strawberry": 0.110,
            "chocolate": 0.030,
            "tray_02": 1.0,
            "paper_towels": PAPER_TOWEL_ROLLS_PER_STRAWBERRY_CUP,
        },
    },
    {
        "code": "strawberry_banana_02",
        "name": "Клубника + банан 0.2",
        "price": 250.0,
        "recipe": {
            "strawberry": 0.040,
            "chocolate": 0.040,
            "tray_02": 1.0,
            "banana": 0.070,
            "paper_towels": PAPER_TOWEL_ROLLS_PER_STRAWBERRY_CUP,
        },
    },
    {
        "code": "banana_02",
        "name": "Банан 0.2",
        "price": 250.0,
        "recipe": {
            "banana": 0.090,
            "chocolate": 0.040,
            "tray_02": 1.0,
        },
    },
    {
        "code": "dubai_banana",
        "name": "Дубайский банан",
        "price": 400.0,
        "recipe": {
            "banana": 0.150,
            "chocolate": 0.050,
            "tray_03": 1.0,
            "pistachio_paste": DUBAI_FILLING_PORTION_KG * DUBAI_FILLING_PISTACHIO_SHARE,
            "kataifi": DUBAI_FILLING_PORTION_KG * DUBAI_FILLING_KATAIFI_SHARE,
        },
    },
)

LEGACY_RECIPES = {
    "S": {"strawberry": 0.2, "chocolate": 0.08},
    "M": {"strawberry": 0.3, "chocolate": 0.12},
    "L": {"strawberry": 0.4, "chocolate": 0.16},
}

ACTIVE_INGREDIENT_CODES = tuple(ingredient["code"] for ingredient in INGREDIENTS)
PRODUCT_PRICES = {product["code"]: float(product["price"]) for product in SALE_PRODUCTS}
PRODUCT_NAMES = {product["code"]: product["name"] for product in SALE_PRODUCTS}
RECIPES = {product["code"]: product["recipe"] for product in SALE_PRODUCTS}
ALL_RECIPES = {**LEGACY_RECIPES, **RECIPES}

MAIN_MENU_BUTTONS = (
    "📊 Отчёт",
    "💰 Продажи",
    "📦 Поставка",
    "🧾 Списание",
    "📉 Остатки",
    "⏱ Часы",
)

BACK_TO_MENU_BUTTON = "↩️ В меню"
