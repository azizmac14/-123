from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.keyboards.reply import get_main_menu_keyboard


def get_router() -> Router:
    router = Router()

    @router.message(CommandStart())
    async def handle_start(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer(
            "Привет! Я помогу вести учёт продаж, поставок, списаний и остатков.\n"
            "Выберите нужный раздел в меню ниже.",
            reply_markup=get_main_menu_keyboard(),
        )

    @router.message(Command("menu"))
    @router.message(Command("cancel"))
    @router.message(F.text == "↩️ В меню")
    async def handle_menu(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer(
            "Главное меню открыто. Выберите действие.",
            reply_markup=get_main_menu_keyboard(),
        )

    return router
