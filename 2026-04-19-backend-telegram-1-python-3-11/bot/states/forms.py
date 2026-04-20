from aiogram.fsm.state import State, StatesGroup


class SalesStates(StatesGroup):
    choosing_point = State()
    entering_date = State()
    entering_quantity = State()


class SupplyStates(StatesGroup):
    choosing_point = State()
    entering_date = State()
    choosing_ingredient = State()
    quantity = State()
    price = State()


class WriteoffStates(StatesGroup):
    choosing_point = State()
    choosing_ingredient = State()
    quantity = State()
    reason = State()


class WorkLogStates(StatesGroup):
    choosing_point = State()
    entering_date = State()
    entering_hours = State()


class ReportStates(StatesGroup):
    entering_date = State()
