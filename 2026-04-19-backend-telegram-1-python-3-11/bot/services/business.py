from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date

from bot.constants import (
    BONUS_RATE,
    BONUS_THRESHOLD,
    HOURLY_RATE,
    POINT_CONFIGS,
    PRODUCT_NAMES,
    PRODUCT_PRICES,
    SALE_PRODUCTS,
)
from bot.database.db import (
    Database,
    make_date_value,
    make_sales_timestamp,
    make_supply_timestamp,
    make_timestamp,
)
from bot.services.calculator import (
    build_consumption,
    calculate_sale_rows,
    format_date_local,
    format_money,
    format_percent,
    format_period_title,
    format_quantity,
    get_period_bounds,
)


@dataclass(slots=True)
class SalesResult:
    point_name: str
    sale_date: date
    quantities: dict[str, int]
    revenue: float
    cost: float
    profit: float
    action: str


@dataclass(slots=True)
class SupplyResult:
    point_name: str
    ingredient_name: str
    supply_date: date
    quantity: float
    unit: str
    price_per_unit: float
    total_cost: float
    new_stock: float
    action: str


@dataclass(slots=True)
class WriteoffResult:
    point_name: str
    ingredient_name: str
    quantity: float
    unit: str
    unit_cost: float
    total_cost: float
    reason: str
    new_stock: float


@dataclass(slots=True)
class WorkLogResult:
    point_name: str
    work_date: date
    hours: float
    daily_revenue: float
    base_salary: float
    bonus_salary: float
    total_salary: float


class BusinessService:
    """Business operations and validations for the bot."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def list_sale_products(self) -> tuple[dict[str, object], ...]:
        return SALE_PRODUCTS

    async def list_points(self):
        return await self.database.get_points()

    async def get_point(self, point_id: int):
        return await self.database.get_point(point_id)

    async def list_ingredients(self):
        return await self.database.get_ingredients()

    async def get_ingredient(self, ingredient_id: int):
        return await self.database.get_ingredient(ingredient_id)

    async def get_sales_quantities_for_date(self, point_id: int, sale_date: date) -> dict[str, int]:
        return await self.database.get_sales_quantities_for_date(point_id, make_date_value(sale_date))

    async def get_supply_for_date(
        self,
        point_id: int,
        ingredient_id: int,
        supply_date: date,
    ) -> dict[str, float] | None:
        return await self.database.get_supply_for_date(
            point_id,
            ingredient_id,
            make_date_value(supply_date),
        )

    def get_point_open_date(self, point_name: str) -> date:
        return POINT_CONFIGS[point_name]["opened_at"]

    def is_point_open_on(self, point_name: str, target_date: date) -> bool:
        return target_date >= self.get_point_open_date(point_name)

    async def process_sales(self, point_id: int, sale_date: date, quantities: dict[str, int]) -> SalesResult:
        point = await self.database.get_point(point_id)
        if point is None:
            raise ValueError("Точка не найдена.")

        if not self.is_point_open_on(point["name"], sale_date):
            raise ValueError(
                f"Точка {point['name']} ещё не работала {format_date_local(sale_date)}."
            )

        sale_date_value = make_date_value(sale_date)
        existing_quantities = await self.database.get_sales_quantities_for_date(point_id, sale_date_value)

        if all(quantity == 0 for quantity in quantities.values()):
            if not existing_quantities:
                raise ValueError("Нельзя сохранить продажу, если все количества равны нулю.")

            await self.database.replace_sales_for_date(
                point_id=point_id,
                sale_date=sale_date_value,
                rows=[],
                created_at=make_sales_timestamp(sale_date),
            )
            return SalesResult(
                point_name=point["name"],
                sale_date=sale_date,
                quantities=quantities,
                revenue=0.0,
                cost=0.0,
                profit=0.0,
                action="cleared",
            )

        missing_prices = [
            PRODUCT_NAMES[product_code]
            for product_code, quantity in quantities.items()
            if quantity > 0 and PRODUCT_PRICES.get(product_code, 0.0) <= 0
        ]
        if missing_prices:
            raise ValueError(
                "Для выбранных позиций не задана цена продажи:\n"
                + "\n".join(f"- {name}" for name in missing_prices)
                + "\n\nЗаполните цены в файле bot/constants.py."
            )

        ingredients = await self.database.get_ingredients()
        ingredient_by_code = {ingredient["code"]: ingredient for ingredient in ingredients}
        consumption = build_consumption(quantities)
        existing_consumption = build_consumption(existing_quantities)

        average_prices: dict[str, float] = {}
        for ingredient_code, required_quantity in consumption.items():
            ingredient = ingredient_by_code.get(ingredient_code)
            if ingredient is None:
                raise ValueError("Не найден ингредиент для расчёта себестоимости.")

            current_stock = await self.database.get_stock(point_id, int(ingredient["id"]))
            available_stock = current_stock + existing_consumption.get(ingredient_code, 0.0)
            if available_stock + 1e-9 < required_quantity:
                raise ValueError(
                    f"Недостаточно ингредиента «{ingredient['name']}» на точке {point['name']}.\n"
                    f"Нужно: {format_quantity(required_quantity)} {ingredient['unit']}\n"
                    f"Доступно после пересчёта: {format_quantity(available_stock)} {ingredient['unit']}"
                )

            average_prices[ingredient_code] = await self.database.get_average_price(
                point_id,
                int(ingredient["id"]),
            )

        rows, revenue, cost, profit = calculate_sale_rows(quantities, average_prices)
        await self.database.replace_sales_for_date(
            point_id=point_id,
            sale_date=sale_date_value,
            rows=rows,
            created_at=make_sales_timestamp(sale_date),
        )

        return SalesResult(
            point_name=point["name"],
            sale_date=sale_date,
            quantities=quantities,
            revenue=revenue,
            cost=cost,
            profit=profit,
            action="updated" if existing_quantities else "created",
        )

    async def process_supply(
        self,
        point_id: int,
        ingredient_id: int,
        quantity: float,
        price_per_unit: float,
        supply_date: date,
    ) -> SupplyResult:
        point = await self.database.get_point(point_id)
        if point is None:
            raise ValueError("Точка не найдена.")

        ingredient = await self.database.get_ingredient(ingredient_id)
        if ingredient is None:
            raise ValueError("Ингредиент не найден.")

        if not self.is_point_open_on(point["name"], supply_date):
            raise ValueError(
                f"Точка {point['name']} ещё не работала {format_date_local(supply_date)}."
            )

        supply_date_value = make_date_value(supply_date)
        existing_supply = await self.database.get_supply_for_date(
            point_id=point_id,
            ingredient_id=ingredient_id,
            supply_date=supply_date_value,
        )
        existing_quantity = float(existing_supply["quantity"]) if existing_supply else 0.0

        current_stock = await self.database.get_stock(point_id, ingredient_id)
        projected_stock = round(current_stock - existing_quantity + quantity, 6)
        if projected_stock + 1e-9 < 0:
            raise ValueError(
                f"Нельзя уменьшить поставку ниже фактического расхода.\n"
                f"Текущий остаток: {format_quantity(current_stock)} {ingredient['unit']}\n"
                f"За эту дату сейчас учтено: {format_quantity(existing_quantity)} {ingredient['unit']}\n"
                f"После изменения останется: {format_quantity(projected_stock)} {ingredient['unit']}"
            )

        if quantity == 0:
            if not existing_supply:
                raise ValueError("Нет поставки за эту дату, чтобы её удалить.")

            await self.database.replace_supply_for_date(
                point_id=point_id,
                ingredient_id=ingredient_id,
                supply_date=supply_date_value,
                quantity=0.0,
                price_per_unit=0.0,
                total_cost=0.0,
                created_at=make_supply_timestamp(supply_date),
            )
            return SupplyResult(
                point_name=point["name"],
                ingredient_name=ingredient["name"],
                supply_date=supply_date,
                quantity=0.0,
                unit=ingredient["unit"],
                price_per_unit=0.0,
                total_cost=0.0,
                new_stock=max(projected_stock, 0.0),
                action="cleared",
            )

        total_cost = round(quantity * price_per_unit, 2)
        await self.database.replace_supply_for_date(
            point_id=point_id,
            ingredient_id=ingredient_id,
            supply_date=supply_date_value,
            quantity=quantity,
            price_per_unit=price_per_unit,
            total_cost=total_cost,
            created_at=make_supply_timestamp(supply_date),
        )

        new_stock = await self.database.get_stock(point_id, ingredient_id)
        return SupplyResult(
            point_name=point["name"],
            ingredient_name=ingredient["name"],
            supply_date=supply_date,
            quantity=quantity,
            unit=ingredient["unit"],
            price_per_unit=price_per_unit,
            total_cost=total_cost,
            new_stock=new_stock,
            action="updated" if existing_supply else "created",
        )

    async def process_writeoff(
        self,
        point_id: int,
        ingredient_id: int,
        quantity: float,
        reason: str,
    ) -> WriteoffResult:
        point = await self.database.get_point(point_id)
        if point is None:
            raise ValueError("Точка не найдена.")

        ingredient = await self.database.get_ingredient(ingredient_id)
        if ingredient is None:
            raise ValueError("Ингредиент не найден.")

        current_stock = await self.database.get_stock(point_id, ingredient_id)
        if current_stock + 1e-9 < quantity:
            raise ValueError(
                f"Недостаточно остатка для списания.\n"
                f"Доступно: {format_quantity(current_stock)} {ingredient['unit']}\n"
                f"Запрошено: {format_quantity(quantity)} {ingredient['unit']}"
            )

        unit_cost = round(await self.database.get_average_price(point_id, ingredient_id), 2)
        total_cost = round(unit_cost * quantity, 2)
        await self.database.add_writeoff(
            point_id=point_id,
            ingredient_id=ingredient_id,
            quantity=quantity,
            reason=reason,
            unit_cost=unit_cost,
            total_cost=total_cost,
            created_at=make_timestamp(),
        )

        new_stock = await self.database.get_stock(point_id, ingredient_id)
        return WriteoffResult(
            point_name=point["name"],
            ingredient_name=ingredient["name"],
            quantity=quantity,
            unit=ingredient["unit"],
            unit_cost=unit_cost,
            total_cost=total_cost,
            reason=reason,
            new_stock=new_stock,
        )

    async def process_work_hours(self, point_id: int, work_date: date, hours: float) -> WorkLogResult:
        point = await self.database.get_point(point_id)
        if point is None:
            raise ValueError("Точка не найдена.")

        if not self.is_point_open_on(point["name"], work_date):
            raise ValueError(
                f"Точка {point['name']} ещё не работала {format_date_local(work_date)}."
            )

        work_date_value = make_date_value(work_date)
        timestamp = make_timestamp()
        await self.database.upsert_work_log(
            point_id=point_id,
            work_date=work_date_value,
            hours=hours,
            created_at=timestamp,
            updated_at=timestamp,
        )

        daily_revenue = await self.database.get_point_daily_revenue(point_id, work_date_value)
        base_salary = round(hours * HOURLY_RATE, 2)
        bonus_salary = round(daily_revenue * BONUS_RATE, 2) if daily_revenue > BONUS_THRESHOLD else 0.0
        total_salary = round(base_salary + bonus_salary, 2)

        return WorkLogResult(
            point_name=point["name"],
            work_date=work_date,
            hours=hours,
            daily_revenue=daily_revenue,
            base_salary=base_salary,
            bonus_salary=bonus_salary,
            total_salary=total_salary,
        )

    async def build_stock_text(self, point_id: int) -> str:
        point = await self.database.get_point(point_id)
        if point is None:
            return "Точка не найдена."

        snapshot = await self.database.get_stock_snapshot(point_id=point_id)
        lines = [f"📉 <b>Остатки по точке {point['name']}</b>", ""]

        for row in snapshot:
            lines.extend(
                [
                    f"<b>{row['ingredient_name']}</b>: {format_quantity(row['balance'])} {row['unit']}",
                    f"Поставка: {format_quantity(row['supplied'])} {row['unit']}",
                    f"Расход на продажи: {format_quantity(row['consumed'])} {row['unit']}",
                    f"Списание: {format_quantity(row['writeoff'])} {row['unit']}",
                    "",
                ]
            )

        return "\n".join(lines).strip()

    async def build_report_text(self, period: str, target_date: date | None = None) -> str:
        start_dt, end_dt = get_period_bounds(period, target_date)
        start_date = start_dt.date()
        end_date = end_dt.date()

        sales_summary, writeoff_summary, work_logs, daily_revenue_rows, points = await asyncio.gather(
            self.database.get_sales_summary(make_timestamp(start_dt), make_timestamp(end_dt)),
            self.database.get_writeoff_summary(make_timestamp(start_dt), make_timestamp(end_dt)),
            self.database.get_work_logs(start_date.isoformat(), end_date.isoformat()),
            self.database.get_daily_revenue(make_timestamp(start_dt), make_timestamp(end_dt)),
            self.database.get_points(),
        )

        sales_by_point = {row["point_id"]: row for row in sales_summary["by_point"]}
        writeoff_by_point = {row["point_id"]: row for row in writeoff_summary["by_point"]}

        hours_by_point: dict[int, float] = {}
        for row in work_logs:
            hours_by_point[row["point_id"]] = hours_by_point.get(row["point_id"], 0.0) + float(row["hours"])

        bonus_by_point: dict[int, float] = {}
        for row in daily_revenue_rows:
            revenue = float(row["revenue"])
            if revenue > BONUS_THRESHOLD:
                bonus_by_point[row["point_id"]] = bonus_by_point.get(row["point_id"], 0.0) + revenue * BONUS_RATE

        total_revenue = sales_summary["totals"]["revenue"]
        total_cost = sales_summary["totals"]["cost"]
        total_writeoff = writeoff_summary["total_loss"]
        total_hours = 0.0
        total_salary_base = 0.0
        total_bonus = 0.0
        total_rent = 0.0

        point_lines = ["<b>По точкам:</b>"]

        for point in points:
            point_id = int(point["id"])
            point_name = point["name"]
            active_days = self._count_active_days(point_name, start_date, end_date)

            if active_days == 0:
                point_lines.append(
                    f"{point_name}: точка ещё не открыта в выбранный период."
                )
                continue

            sale_row = sales_by_point.get(
                point_id,
                {"items": 0, "revenue": 0.0, "cost": 0.0, "profit": 0.0},
            )
            writeoff_loss = float(writeoff_by_point.get(point_id, {"loss": 0.0})["loss"])
            hours = round(hours_by_point.get(point_id, 0.0), 2)
            salary_base = round(hours * HOURLY_RATE, 2)
            bonus_salary = round(bonus_by_point.get(point_id, 0.0), 2)
            payroll_total = round(salary_base + bonus_salary, 2)
            rent_total = self._calculate_rent_for_period(point_name, start_date, end_date)

            revenue = float(sale_row["revenue"])
            cost = float(sale_row["cost"])
            variable_expenses = round(cost + writeoff_loss + payroll_total, 2)
            margin_value = round(revenue - variable_expenses, 2)
            margin_pct = (margin_value / revenue * 100) if revenue > 0 else 0.0
            net_profit = round(margin_value - rent_total, 2)
            profitability_pct = (net_profit / revenue * 100) if revenue > 0 else 0.0

            total_hours += hours
            total_salary_base += salary_base
            total_bonus += bonus_salary
            total_rent += rent_total

            point_lines.append(
                f"{point_name}: выручка {format_money(revenue)}, "
                f"себестоимость {format_money(cost)}, "
                f"списания {format_money(writeoff_loss)}, "
                f"часы {format_quantity(hours)}, "
                f"зарплата {format_money(payroll_total)}, "
                f"аренда {format_money(rent_total)}, "
                f"маржа {format_percent(margin_pct)}, "
                f"рентабельность {format_percent(profitability_pct)}"
            )

        total_payroll = round(total_salary_base + total_bonus, 2)
        total_variable_expenses = round(total_cost + total_writeoff + total_payroll, 2)
        total_margin = round(total_revenue - total_variable_expenses, 2)
        total_net_profit = round(total_margin - total_rent, 2)
        total_margin_pct = (total_margin / total_revenue * 100) if total_revenue > 0 else 0.0
        total_profitability_pct = (
            total_net_profit / total_revenue * 100 if total_revenue > 0 else 0.0
        )

        payroll_caption = "Зарплата к выплате за неделю" if period == "week" else "Зарплата по часам"

        lines = [
            f"📊 <b>Отчёт {format_period_title(period, target_date)}</b>",
            "",
            f"Продано позиций: <b>{sales_summary['totals']['items']} шт.</b>",
            f"Выручка: <b>{format_money(total_revenue)}</b>",
            f"Себестоимость продаж: <b>{format_money(total_cost)}</b>",
            f"Списания: <b>{format_money(total_writeoff)}</b>",
            f"Отработано часов: <b>{format_quantity(total_hours)}</b>",
            f"{payroll_caption}: <b>{format_money(total_salary_base)}</b>",
            f"Бонус 3% при кассе выше {format_money(BONUS_THRESHOLD)}: <b>{format_money(total_bonus)}</b>",
            f"Аренда за период: <b>{format_money(total_rent)}</b>",
            f"Переменные расходы: <b>{format_money(total_variable_expenses)}</b>",
            f"Маржа: <b>{format_money(total_margin)}</b> ({format_percent(total_margin_pct)})",
            f"Чистая прибыль: <b>{format_money(total_net_profit)}</b>",
            f"Рентабельность: <b>{format_percent(total_profitability_pct)}</b>",
            "",
            *point_lines,
        ]

        return "\n".join(lines)

    def _count_active_days(self, point_name: str, start_date: date, end_date: date) -> int:
        open_date = self.get_point_open_date(point_name)
        active_start = max(start_date, open_date)
        if active_start >= end_date:
            return 0
        return (end_date - active_start).days

    def _calculate_rent_for_period(self, point_name: str, start_date: date, end_date: date) -> float:
        point_config = POINT_CONFIGS[point_name]
        monthly_rent = float(point_config["monthly_rent"])
        open_date = point_config["opened_at"]

        current_month = date(start_date.year, start_date.month, 1)
        total_rent = 0.0

        while current_month < end_date:
            if current_month.month == 12:
                next_month = date(current_month.year + 1, 1, 1)
            else:
                next_month = date(current_month.year, current_month.month + 1, 1)

            month_active_start = max(current_month, open_date)
            month_active_days = (next_month - month_active_start).days

            if month_active_days > 0:
                period_start = max(start_date, month_active_start)
                period_end = min(end_date, next_month)
                period_days = (period_end - period_start).days
                if period_days > 0:
                    total_rent += monthly_rent / month_active_days * period_days

            current_month = next_month

        return round(total_rent, 2)
