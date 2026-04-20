from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_report_keyboard
from bot.keyboards.reply import get_cancel_keyboard, get_main_menu_keyboard
from bot.services.business import BusinessService
from bot.services.validators import parse_report_date
from bot.states.forms import ReportStates


def get_router(service: BusinessService) -> Router:
    router = Router()

    @router.message(F.text == "📊 Отчёт")
    async def show_report_menu(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer(
            "Выберите период для отчёта.",
            reply_markup=build_report_keyboard(),
        )

    @router.callback_query(F.data == "report:today")
    async def show_today_report(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        text = await service.build_report_text("today")
        if callback.message:
            await callback.message.edit_text(text)
        await callback.answer()

    @router.callback_query(F.data == "report:week")
    async def show_week_report(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        text = await service.build_report_text("week")
        if callback.message:
            await callback.message.edit_text(text)
        await callback.answer()

    @router.callback_query(F.data == "report:month")
    async def show_month_report(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        text = await service.build_report_text("month")
        if callback.message:
            await callback.message.edit_text(text)
        await callback.answer()

    @router.callback_query(F.data == "report:day")
    async def request_report_date(callback: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(ReportStates.entering_date)
        if callback.message:
            await callback.message.edit_text("Выбран отчёт за конкретный день.")
            await callback.message.answer(
                "Введите дату в формате ДД.ММ.ГГГГ или YYYY-MM-DD.\n"
                "Можно написать `сегодня`.",
                reply_markup=get_cancel_keyboard(),
            )
        await callback.answer()

    @router.message(ReportStates.entering_date)
    async def show_selected_day_report(message: Message, state: FSMContext) -> None:
        try:
            target_date = parse_report_date(message.text)
        except ValueError as error:
            await message.answer(str(error), reply_markup=get_cancel_keyboard())
            return

        text = await service.build_report_text("day", target_date=target_date)
        await state.clear()
        await message.answer(text, reply_markup=get_main_menu_keyboard())

    return router
