from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_ingredients_keyboard, build_points_keyboard
from bot.keyboards.reply import get_cancel_keyboard, get_main_menu_keyboard
from bot.services.business import BusinessService, SupplyResult
from bot.services.calculator import format_date_local, format_money, format_quantity
from bot.services.validators import (
    parse_non_negative_float,
    parse_positive_float,
    parse_report_date,
)
from bot.states.forms import SupplyStates


def _build_supply_result_text(result: SupplyResult) -> str:
    if result.action == "cleared":
        return "\n".join(
            [
                f"Поставка за <b>{format_date_local(result.supply_date)}</b> удалена для точки <b>{result.point_name}</b>.",
                f"Ингредиент: <b>{result.ingredient_name}</b>",
                f"Новый остаток: <b>{format_quantity(result.new_stock)} {result.unit}</b>",
            ]
        )

    action_line = "Поставка обновлена" if result.action == "updated" else "Поставка сохранена"
    return "\n".join(
        [
            f"{action_line} для точки <b>{result.point_name}</b>.",
            f"Дата: <b>{format_date_local(result.supply_date)}</b>",
            f"Ингредиент: <b>{result.ingredient_name}</b>",
            f"Количество: <b>{format_quantity(result.quantity)} {result.unit}</b>",
            f"Цена за {result.unit}: <b>{format_money(result.price_per_unit)}</b>",
            f"Сумма: <b>{format_money(result.total_cost)}</b>",
            f"Новый остаток: <b>{format_quantity(result.new_stock)} {result.unit}</b>",
        ]
    )


def get_router(service: BusinessService) -> Router:
    router = Router()

    @router.message(F.text == "📦 Поставка")
    async def start_supply(message: Message, state: FSMContext) -> None:
        await state.clear()
        points = await service.list_points()
        await state.set_state(SupplyStates.choosing_point)
        await message.answer(
            "Выберите точку для поставки.",
            reply_markup=build_points_keyboard(points, "supply_point"),
        )

    @router.callback_query(SupplyStates.choosing_point, F.data.startswith("supply_point:"))
    async def choose_supply_point(callback: CallbackQuery, state: FSMContext) -> None:
        point_id = int(callback.data.split(":", maxsplit=1)[1])
        point = await service.get_point(point_id)
        if point is None:
            await callback.answer("Точка не найдена.", show_alert=True)
            return

        await state.update_data(point_id=point_id, point_name=point["name"])
        await state.set_state(SupplyStates.entering_date)

        if callback.message:
            await callback.message.edit_text(f"Точка выбрана: {point['name']}")
            await callback.message.answer(
                "Введите дату поставки в формате ДД.ММ.ГГГГ или YYYY-MM-DD.",
                reply_markup=get_cancel_keyboard(),
            )

        await callback.answer()

    @router.message(SupplyStates.entering_date)
    async def choose_supply_date(message: Message, state: FSMContext) -> None:
        try:
            supply_date = parse_report_date(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        ingredients = await service.list_ingredients()
        await state.update_data(supply_date=supply_date.isoformat())
        await state.set_state(SupplyStates.choosing_ingredient)
        await message.answer(
            f"Дата поставки: <b>{format_date_local(supply_date)}</b>\nВыберите ингредиент.",
            reply_markup=build_ingredients_keyboard(ingredients, "supply_ingredient"),
        )

    @router.callback_query(
        SupplyStates.choosing_ingredient,
        F.data.startswith("supply_ingredient:"),
    )
    async def choose_supply_ingredient(callback: CallbackQuery, state: FSMContext) -> None:
        ingredient_id = int(callback.data.split(":", maxsplit=1)[1])
        ingredient = await service.get_ingredient(ingredient_id)
        if ingredient is None:
            await callback.answer("Ингредиент не найден.", show_alert=True)
            return

        data = await state.get_data()
        supply_date = parse_report_date(str(data.get("supply_date", "")))
        existing_supply = await service.get_supply_for_date(
            point_id=int(data["point_id"]),
            ingredient_id=ingredient_id,
            supply_date=supply_date,
        )
        existing_quantity = float(existing_supply["quantity"]) if existing_supply else 0.0
        existing_price = float(existing_supply["price_per_unit"]) if existing_supply else 0.0

        await state.update_data(
            ingredient_id=ingredient_id,
            ingredient_name=ingredient["name"],
            unit=ingredient["unit"],
            existing_quantity=existing_quantity,
            existing_price=existing_price,
        )
        await state.set_state(SupplyStates.quantity)

        if callback.message:
            await callback.message.edit_text(f"Ингредиент выбран: {ingredient['name']}")
            lines = [f"Введите количество в {ingredient['unit']}."]
            if existing_supply:
                lines.extend(
                    [
                        f"За {format_date_local(supply_date)} уже есть поставка:",
                        f"Количество: <b>{format_quantity(existing_quantity)} {ingredient['unit']}</b>",
                        f"Цена за {ingredient['unit']}: <b>{format_money(existing_price)}</b>",
                        "Введите 0, если нужно удалить эту поставку.",
                    ]
                )
            else:
                lines.append("Допустимы только неотрицательные числа.")

            await callback.message.answer("\n".join(lines), reply_markup=get_cancel_keyboard())

        await callback.answer()

    @router.message(SupplyStates.quantity)
    async def save_supply_quantity(message: Message, state: FSMContext) -> None:
        try:
            quantity = parse_non_negative_float(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        data = await state.get_data()
        unit = str(data.get("unit", "ед."))
        supply_date = parse_report_date(str(data.get("supply_date", "")))

        if quantity == 0:
            try:
                result = await service.process_supply(
                    point_id=int(data["point_id"]),
                    ingredient_id=int(data["ingredient_id"]),
                    quantity=0.0,
                    price_per_unit=float(data.get("existing_price", 0.0)),
                    supply_date=supply_date,
                )
            except ValueError as error:
                await message.answer(str(error), reply_markup=get_cancel_keyboard())
                return
            except Exception:
                await state.clear()
                await message.answer(
                    "Не удалось обновить поставку из-за внутренней ошибки. Попробуйте ещё раз.",
                    reply_markup=get_main_menu_keyboard(),
                )
                return

            await state.clear()
            await message.answer(
                _build_supply_result_text(result),
                reply_markup=get_main_menu_keyboard(),
            )
            return

        await state.update_data(quantity=quantity)
        await state.set_state(SupplyStates.price)
        existing_price = float(data.get("existing_price", 0.0))

        if existing_price > 0:
            await message.answer(
                f"Введите цену за {unit} или отправьте <b>-</b>, чтобы оставить прежнюю "
                f"{format_money(existing_price)}.",
                reply_markup=get_cancel_keyboard(),
            )
            return

        await message.answer(
            f"Введите цену за {unit}. Допустимы только положительные числа.",
            reply_markup=get_cancel_keyboard(),
        )

    @router.message(SupplyStates.price)
    async def save_supply_price(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        raw_price = (message.text or "").strip()

        if raw_price in {"-", "="}:
            existing_price = float(data.get("existing_price", 0.0))
            if existing_price <= 0:
                await message.answer(
                    "Нет старой цены для подстановки. Введите число.",
                    reply_markup=get_cancel_keyboard(),
                )
                return
            price = existing_price
        else:
            try:
                price = parse_positive_float(raw_price)
            except ValueError as error:
                await message.answer(str(error), reply_markup=get_cancel_keyboard())
                return

        try:
            result = await service.process_supply(
                point_id=int(data["point_id"]),
                ingredient_id=int(data["ingredient_id"]),
                quantity=float(data["quantity"]),
                price_per_unit=price,
                supply_date=parse_report_date(str(data.get("supply_date", ""))),
            )
        except ValueError as error:
            await state.clear()
            await message.answer(str(error), reply_markup=get_main_menu_keyboard())
            return
        except Exception:
            await state.clear()
            await message.answer(
                "Не удалось сохранить поставку из-за внутренней ошибки. Попробуйте ещё раз.",
                reply_markup=get_main_menu_keyboard(),
            )
            return

        await state.clear()
        await message.answer(
            _build_supply_result_text(result),
            reply_markup=get_main_menu_keyboard(),
        )

    return router
