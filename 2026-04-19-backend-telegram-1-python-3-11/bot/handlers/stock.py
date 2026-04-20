from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_points_keyboard
from bot.services.business import BusinessService


def get_router(service: BusinessService) -> Router:
    router = Router()

    @router.message(F.text == "📉 Остатки")
    async def choose_point_for_stock(message: Message) -> None:
        points = await service.list_points()
        await message.answer(
            "Выберите точку для просмотра остатков.",
            reply_markup=build_points_keyboard(points, "stock_point"),
        )

    @router.callback_query(F.data.startswith("stock_point:"))
    async def show_stock(callback: CallbackQuery) -> None:
        point_id = int(callback.data.split(":", maxsplit=1)[1])
        text = await service.build_stock_text(point_id)
        if callback.message:
            await callback.message.edit_text(text)
        await callback.answer()

    return router
