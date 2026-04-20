from collections.abc import Sequence

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def build_points_keyboard(points: Sequence, prefix: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for point in points:
        builder.button(text=point["name"], callback_data=f"{prefix}:{point['id']}")
    builder.adjust(1)
    return builder.as_markup()


def build_ingredients_keyboard(ingredients: Sequence, prefix: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for ingredient in ingredients:
        builder.button(text=ingredient["name"], callback_data=f"{prefix}:{ingredient['id']}")
    builder.adjust(1)
    return builder.as_markup()


def build_report_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Сегодня", callback_data="report:today")
    builder.button(text="День", callback_data="report:day")
    builder.button(text="Неделя", callback_data="report:week")
    builder.button(text="Месяц", callback_data="report:month")
    builder.adjust(2)
    return builder.as_markup()
