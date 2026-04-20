from aiogram import Router

from bot.services.business import BusinessService

from .common import get_router as get_common_router
from .reports import get_router as get_reports_router
from .sales import get_router as get_sales_router
from .stock import get_router as get_stock_router
from .supplies import get_router as get_supplies_router
from .worktime import get_router as get_worktime_router
from .writeoffs import get_router as get_writeoffs_router


def get_routers(service: BusinessService) -> list[Router]:
    return [
        get_common_router(),
        get_sales_router(service),
        get_supplies_router(service),
        get_writeoffs_router(service),
        get_worktime_router(service),
        get_reports_router(service),
        get_stock_router(service),
    ]
