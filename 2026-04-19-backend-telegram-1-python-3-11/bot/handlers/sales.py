from datetime import date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_points_keyboard
from bot.keyboards.reply import get_cancel_keyboard, get_main_menu_keyboard
from bot.services.business import BusinessService
from bot.services.calculator import format_date_local, format_money
from bot.services.sales_table import looks_like_sales_table, parse_sales_table
from bot.services.validators import parse_non_negative_int, parse_report_date
from bot.states.forms import SalesStates


def _build_sales_question(
    products: tuple[dict[str, object], ...],
    index: int,
    sale_date: date,
    existing_quantities: dict[str, int],
) -> str:
    product = products[index]
    price = float(product["price"])
    price_text = format_money(price) if price > 0 else "не задана"
    current_quantity = existing_quantities.get(str(product["code"]), 0)
    return (
        f"Дата продаж: <b>{format_date_local(sale_date)}</b>\n"
        f"Позиция {index + 1} из {len(products)}\n"
        f"<b>{product['name']}</b>\n"
        f"Цена продажи: <b>{price_text}</b>\n"
        f"Сейчас сохранено: <b>{current_quantity} шт.</b>\n\n"
        "Введите новое количество. Можно ввести 0."
    )


def _build_existing_sales_summary(
    products: tuple[dict[str, object], ...],
    existing_quantities: dict[str, int],
) -> str:
    lines = []
    for product in products:
        product_code = str(product["code"])
        quantity = existing_quantities.get(product_code, 0)
        if quantity > 0:
            lines.append(f"{product['name']}: {quantity} шт.")

    if not lines:
        return "За эту дату продаж ещё нет. Будет создана новая запись."

    return "За эту дату уже есть продажи:\n" + "\n".join(lines)


def _build_sales_table_hint() -> str:
    return (
        "Можно прислать все продажи таблицей одним сообщением. Таблица заменит продажи за весь день.\n"
        "Если позицию не указать, она будет считаться как 0.\n\n"
        "<pre>Позиция | Количество\n"
        "Дубайский шоколад | 3\n"
        "Стандарт 0.3 | 5\n"
        "Банан 0.2 | 2</pre>\n"
        "Поддерживаются разделители: tab, <code>|</code>, <code>;</code>, <code>:</code>."
    )


def _build_sales_result_text(
    products: tuple[dict[str, object], ...],
    result,
) -> str:
    if result.action == "cleared":
        return "\n".join(
            [
                f"Продажи очищены для точки <b>{result.point_name}</b>.",
                f"Дата: <b>{format_date_local(result.sale_date)}</b>",
                "Списание сырья по техкартам автоматически пересчитано.",
            ]
        )

    sale_lines = []
    for product in products:
        product_code = str(product["code"])
        product_quantity = result.quantities.get(product_code, 0)
        if product_quantity > 0:
            sale_lines.append(f"{product['name']}: {product_quantity} шт.")

    title = "Продажи обновлены" if result.action == "updated" else "Продажи сохранены"
    return "\n".join(
        [
            f"{title} для точки <b>{result.point_name}</b>.",
            f"Дата: <b>{format_date_local(result.sale_date)}</b>",
            "",
            *sale_lines,
            "",
            f"Выручка: <b>{format_money(result.revenue)}</b>",
            f"Себестоимость: <b>{format_money(result.cost)}</b>",
            f"Прибыль: <b>{format_money(result.profit)}</b>",
            "Списание сырья по техкартам автоматически пересчитано.",
        ]
    )


async def _finish_sales_input(
    message: Message,
    state: FSMContext,
    service: BusinessService,
    quantities: dict[str, int],
) -> None:
    data = await state.get_data()
    sale_date = parse_report_date(str(data["sale_date"]))
    products = service.list_sale_products()

    try:
        result = await service.process_sales(
            point_id=int(data["point_id"]),
            sale_date=sale_date,
            quantities=quantities,
        )
    except ValueError as error:
        await state.clear()
        await message.answer(str(error), reply_markup=get_main_menu_keyboard())
        return
    except Exception:
        await state.clear()
        await message.answer(
            "Не удалось сохранить продажи из-за внутренней ошибки. Попробуйте ещё раз.",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    await state.clear()
    await message.answer(
        _build_sales_result_text(products, result),
        reply_markup=get_main_menu_keyboard(),
    )


def get_router(service: BusinessService) -> Router:
    router = Router()

    @router.message(F.text == "💰 Продажи")
    async def start_sales(message: Message, state: FSMContext) -> None:
        await state.clear()
        points = await service.list_points()
        await state.set_state(SalesStates.choosing_point)
        await message.answer(
            "Выберите точку для внесения или редактирования продаж.",
            reply_markup=build_points_keyboard(points, "sales_point"),
        )

    @router.callback_query(SalesStates.choosing_point, F.data.startswith("sales_point:"))
    async def choose_sales_point(callback: CallbackQuery, state: FSMContext) -> None:
        point_id = int(callback.data.split(":", maxsplit=1)[1])
        point = await service.get_point(point_id)
        if point is None:
            await callback.answer("Точка не найдена.", show_alert=True)
            return

        await state.update_data(point_id=point_id, point_name=point["name"])
        await state.set_state(SalesStates.entering_date)

        if callback.message:
            await callback.message.edit_text(f"Точка выбрана: {point['name']}")
            await callback.message.answer(
                "Введите дату продаж в формате ДД.ММ.ГГГГ или YYYY-MM-DD.\n"
                "Можно выбрать любой день и перезаписать продажи за него.",
                reply_markup=get_cancel_keyboard(),
            )

        await callback.answer()

    @router.message(SalesStates.entering_date)
    async def save_sales_date(message: Message, state: FSMContext) -> None:
        try:
            sale_date = parse_report_date(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        data = await state.get_data()
        point_name = str(data["point_name"])
        if not service.is_point_open_on(point_name, sale_date):
            await message.answer(
                f"Точка {point_name} ещё не работала {format_date_local(sale_date)}.",
                reply_markup=get_cancel_keyboard(),
            )
            return

        products = service.list_sale_products()
        existing_quantities = await service.get_sales_quantities_for_date(
            int(data["point_id"]),
            sale_date,
        )

        await state.update_data(
            sale_date=sale_date.isoformat(),
            product_index=0,
            quantities={},
            existing_quantities=existing_quantities,
        )
        await state.set_state(SalesStates.entering_quantity)

        await message.answer(
            _build_existing_sales_summary(products, existing_quantities),
            reply_markup=get_cancel_keyboard(),
        )
        await message.answer(
            _build_sales_table_hint(),
            reply_markup=get_cancel_keyboard(),
        )
        await message.answer(
            _build_sales_question(products, 0, sale_date, existing_quantities),
            reply_markup=get_cancel_keyboard(),
        )

    @router.message(SalesStates.entering_quantity)
    async def save_sales_quantity(message: Message, state: FSMContext) -> None:
        products = service.list_sale_products()

        if looks_like_sales_table(message.text, products):
            try:
                table_quantities = parse_sales_table(message.text or "", products)
            except ValueError as error:
                await message.answer(str(error), reply_markup=get_cancel_keyboard())
                return

            await _finish_sales_input(message, state, service, table_quantities)
            return

        try:
            quantity = parse_non_negative_int(message.text)
        except ValueError as error:
            await message.answer(
                str(error) + "\n\nЕсли хотите, можете вместо этого прислать продажи таблицей одним сообщением.",
                reply_markup=get_cancel_keyboard(),
            )
            return

        data = await state.get_data()
        product_index = int(data.get("product_index", 0))
        quantities = dict(data.get("quantities", {}))
        existing_quantities = dict(data.get("existing_quantities", {}))
        sale_date = parse_report_date(str(data["sale_date"]))

        current_product = products[product_index]
        quantities[str(current_product["code"])] = quantity

        next_index = product_index + 1
        if next_index < len(products):
            await state.update_data(product_index=next_index, quantities=quantities)
            await message.answer(
                _build_sales_question(products, next_index, sale_date, existing_quantities),
                reply_markup=get_cancel_keyboard(),
            )
            return

        await _finish_sales_input(message, state, service, quantities)

    return router
