from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Mapping

from bot.constants import PRODUCT_NAMES, PRODUCT_PRICES, RECIPES, SALE_PRODUCTS


def get_sale_products() -> tuple[dict[str, object], ...]:
    return SALE_PRODUCTS


def get_product_name(product_code: str) -> str:
    return PRODUCT_NAMES.get(product_code, product_code)


def build_consumption(product_quantities: Mapping[str, int]) -> dict[str, float]:
    consumption: dict[str, float] = defaultdict(float)
    for product_code, quantity in product_quantities.items():
        for ingredient_code, per_unit in RECIPES.get(product_code, {}).items():
            consumption[ingredient_code] += per_unit * quantity
    return dict(consumption)


def calculate_sale_rows(
    product_quantities: Mapping[str, int],
    average_prices: Mapping[str, float],
) -> tuple[list[dict[str, float | int | str]], float, float, float]:
    rows: list[dict[str, float | int | str]] = []
    total_revenue = 0.0
    total_cost = 0.0

    for product in SALE_PRODUCTS:
        product_code = str(product["code"])
        quantity = int(product_quantities.get(product_code, 0))
        if quantity <= 0:
            continue

        recipe = RECIPES[product_code]
        unit_cost = sum(
            per_unit * average_prices.get(ingredient_code, 0.0)
            for ingredient_code, per_unit in recipe.items()
        )
        unit_price = PRODUCT_PRICES[product_code]
        revenue = unit_price * quantity
        total_cost_for_product = unit_cost * quantity
        profit = revenue - total_cost_for_product

        rows.append(
            {
                "size": product_code,
                "product_name": str(product["name"]),
                "quantity": quantity,
                "unit_price": round(unit_price, 2),
                "unit_cost": round(unit_cost, 2),
                "total_cost": round(total_cost_for_product, 2),
                "revenue": round(revenue, 2),
                "profit": round(profit, 2),
            }
        )

        total_revenue += revenue
        total_cost += total_cost_for_product

    total_profit = total_revenue - total_cost
    return rows, round(total_revenue, 2), round(total_cost, 2), round(total_profit, 2)


def format_money(value: float) -> str:
    return f"{value:.2f} ₽"


def format_quantity(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def format_percent(value: float) -> str:
    return f"{value:.2f}%"


def format_date_local(day: date) -> str:
    return day.strftime("%d.%m.%Y")


def get_period_bounds(period: str, target_date: date | None = None) -> tuple[datetime, datetime]:
    base_date = target_date or date.today()

    if period in {"today", "day"}:
        start_date = base_date
        end_date = start_date + timedelta(days=1)
    elif period == "week":
        start_date = base_date - timedelta(days=base_date.weekday())
        end_date = base_date + timedelta(days=1)
    elif period == "month":
        start_date = base_date.replace(day=1)
        end_date = base_date + timedelta(days=1)
    else:
        raise ValueError("Неизвестный период отчёта.")

    start_dt = datetime.combine(start_date, time.min)
    end_dt = datetime.combine(end_date, time.min)
    return start_dt, end_dt


def format_period_title(period: str, target_date: date | None = None) -> str:
    base_date = target_date or date.today()

    if period == "today":
        return f"за сегодня ({format_date_local(base_date)})"
    if period == "day":
        return f"за день {format_date_local(base_date)}"
    if period == "week":
        week_start = base_date - timedelta(days=base_date.weekday())
        return f"за неделю {format_date_local(week_start)} - {format_date_local(base_date)}"
    if period == "month":
        month_start = base_date.replace(day=1)
        return f"за период {format_date_local(month_start)} - {format_date_local(base_date)}"
    raise ValueError("Неизвестный период отчёта.")
