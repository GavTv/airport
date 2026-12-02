from aiogram.fsm.state import State, StatesGroup


class SubscriptionFlow(StatesGroup):
    origin = State()
    destination = State()
    travel_date = State()
