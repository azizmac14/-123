from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_ingredients_keyboard, build_points_keyboard
from bot.keyboards.reply import get_cancel_keyboard, get_main_menu_keyboard
from bot.services.business import BusinessService
from bot.services.calculator import format_money, format_quantity
from bot.services.validators import parse_positive_float
from bot.states.forms import WriteoffStates


def get_router(service: BusinessService) -> Router:
    router = Router()

    @router.message(F.text == "🧾 Списание")
    async def start_writeoff(message: Message, state: FSMContext) -> None:
        await state.clear()
        points = await service.list_points()
        await state.set_state(WriteoffStates.choosing_point)
        await message.answer(
            "Выберите точку для списания.",
            reply_markup=build_points_keyboard(points, "writeoff_point"),
        )

    @router.callback_query(WriteoffStates.choosing_point, F.data.startswith("writeoff_point:"))
    async def choose_writeoff_point(callback: CallbackQuery, state: FSMContext) -> None:
        point_id = int(callback.data.split(":", maxsplit=1)[1])
        point = await service.get_point(point_id)
        if point is None:
            await callback.answer("Точка не найдена.", show_alert=True)
            return

        ingredients = await service.list_ingredients()
        await state.update_data(point_id=point_id, point_name=point["name"])
        await state.set_state(WriteoffStates.choosing_ingredient)

        if callback.message:
            await callback.message.edit_text(f"Точка выбрана: {point['name']}")
            await callback.message.answer(
                "Выберите ингредиент для списания.",
                reply_markup=build_ingredients_keyboard(ingredients, "writeoff_ingredient"),
            )

        await callback.answer()

    @router.callback_query(
        WriteoffStates.choosing_ingredient,
        F.data.startswith("writeoff_ingredient:"),
    )
    async def choose_writeoff_ingredient(callback: CallbackQuery, state: FSMContext) -> None:
        ingredient_id = int(callback.data.split(":", maxsplit=1)[1])
        ingredient = await service.get_ingredient(ingredient_id)
        if ingredient is None:
            await callback.answer("Ингредиент не найден.", show_alert=True)
            return

        await state.update_data(
            ingredient_id=ingredient_id,
            ingredient_name=ingredient["name"],
            unit=ingredient["unit"],
        )
        await state.set_state(WriteoffStates.quantity)

        if callback.message:
            await callback.message.edit_text(f"Ингредиент выбран: {ingredient['name']}")
            await callback.message.answer(
                f"Введите количество для списания в {ingredient['unit']}.",
                reply_markup=get_cancel_keyboard(),
            )

        await callback.answer()

    @router.message(WriteoffStates.quantity)
    async def save_writeoff_quantity(message: Message, state: FSMContext) -> None:
        try:
            quantity = parse_positive_float(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        await state.update_data(quantity=quantity)
        await state.set_state(WriteoffStates.reason)
        await message.answer(
            "Введите причину списания.",
            reply_markup=get_cancel_keyboard(),
        )

    @router.message(WriteoffStates.reason)
    async def save_writeoff_reason(message: Message, state: FSMContext) -> None:
        reason = (message.text or "").strip()
        if not reason:
            await message.answer("Причина списания не может быть пустой.", reply_markup=get_cancel_keyboard())
            return

        data = await state.get_data()
        try:
            result = await service.process_writeoff(
                point_id=int(data["point_id"]),
                ingredient_id=int(data["ingredient_id"]),
                quantity=float(data["quantity"]),
                reason=reason,
            )
        except ValueError as error:
            await state.clear()
            await message.answer(str(error), reply_markup=get_main_menu_keyboard())
            return
        except Exception:
            await state.clear()
            await message.answer(
                "Не удалось сохранить списание из-за внутренней ошибки. Попробуйте ещё раз.",
                reply_markup=get_main_menu_keyboard(),
            )
            return

        await state.clear()
        await message.answer(
            "\n".join(
                [
                    f"Списание сохранено для точки <b>{result.point_name}</b>.",
                    f"Ингредиент: <b>{result.ingredient_name}</b>",
                    f"Количество: <b>{format_quantity(result.quantity)} {result.unit}</b>",
                    f"Себестоимость списания: <b>{format_money(result.total_cost)}</b>",
                    f"Причина: <b>{escape(result.reason)}</b>",
                    f"Новый остаток: <b>{format_quantity(result.new_stock)} {result.unit}</b>",
                ]
            ),
            reply_markup=get_main_menu_keyboard(),
        )

    return router
