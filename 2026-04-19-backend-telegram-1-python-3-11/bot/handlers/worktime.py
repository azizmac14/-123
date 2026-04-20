from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_points_keyboard
from bot.keyboards.reply import get_cancel_keyboard, get_main_menu_keyboard
from bot.services.business import BusinessService
from bot.services.calculator import format_date_local, format_money, format_quantity
from bot.services.validators import parse_positive_float, parse_report_date
from bot.states.forms import WorkLogStates


def get_router(service: BusinessService) -> Router:
    router = Router()

    @router.message(F.text == "⏱ Часы")
    async def start_work_log(message: Message, state: FSMContext) -> None:
        await state.clear()
        points = await service.list_points()
        await state.set_state(WorkLogStates.choosing_point)
        await message.answer(
            "Выберите точку для внесения часов.\n"
            "Сохраняются суммарные часы за день по точке.",
            reply_markup=build_points_keyboard(points, "worklog_point"),
        )

    @router.callback_query(WorkLogStates.choosing_point, F.data.startswith("worklog_point:"))
    async def choose_work_log_point(callback: CallbackQuery, state: FSMContext) -> None:
        point_id = int(callback.data.split(":", maxsplit=1)[1])
        point = await service.get_point(point_id)
        if point is None:
            await callback.answer("Точка не найдена.", show_alert=True)
            return

        await state.update_data(point_id=point_id, point_name=point["name"])
        await state.set_state(WorkLogStates.entering_date)

        if callback.message:
            await callback.message.edit_text(f"Точка выбрана: {point['name']}")
            await callback.message.answer(
                "Введите дату в формате ДД.ММ.ГГГГ или YYYY-MM-DD.\n"
                "Можно написать `сегодня`.",
                reply_markup=get_cancel_keyboard(),
            )

        await callback.answer()

    @router.message(WorkLogStates.entering_date)
    async def save_work_log_date(message: Message, state: FSMContext) -> None:
        try:
            work_date = parse_report_date(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        data = await state.get_data()
        point_name = str(data["point_name"])
        if not service.is_point_open_on(point_name, work_date):
            await message.answer(
                f"Точка {point_name} ещё не работала {format_date_local(work_date)}.",
                reply_markup=get_cancel_keyboard(),
            )
            return

        await state.update_data(work_date=work_date.isoformat())
        await state.set_state(WorkLogStates.entering_hours)
        await message.answer(
            "Введите суммарные часы за этот день.\n"
            "Например: 10 или 7.5\n"
            "Если запись за день уже есть, часы будут обновлены.",
            reply_markup=get_cancel_keyboard(),
        )

    @router.message(WorkLogStates.entering_hours)
    async def save_work_log_hours(message: Message, state: FSMContext) -> None:
        try:
            hours = parse_positive_float(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        data = await state.get_data()
        work_date = parse_report_date(str(data["work_date"]))

        try:
            result = await service.process_work_hours(
                point_id=int(data["point_id"]),
                work_date=work_date,
                hours=hours,
            )
        except ValueError as error:
            await state.clear()
            await message.answer(str(error), reply_markup=get_main_menu_keyboard())
            return
        except Exception:
            await state.clear()
            await message.answer(
                "Не удалось сохранить часы из-за внутренней ошибки. Попробуйте ещё раз.",
                reply_markup=get_main_menu_keyboard(),
            )
            return

        await state.clear()
        await message.answer(
            "\n".join(
                [
                    f"Часы сохранены для точки <b>{result.point_name}</b>.",
                    f"Дата: <b>{format_date_local(result.work_date)}</b>",
                    f"Часы: <b>{format_quantity(result.hours)}</b>",
                    f"Касса за день: <b>{format_money(result.daily_revenue)}</b>",
                    f"Зарплата по часам: <b>{format_money(result.base_salary)}</b>",
                    f"Бонус 3%: <b>{format_money(result.bonus_salary)}</b>",
                    f"Итого к выплате: <b>{format_money(result.total_salary)}</b>",
                ]
            ),
            reply_markup=get_main_menu_keyboard(),
        )

    return router
