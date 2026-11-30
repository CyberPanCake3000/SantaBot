from aiogram.fsm.state import State, StatesGroup


class CreateGame(StatesGroup):
    name = State()
    budget = State()
    currency = State()
    currency_custom = State()
    timezone = State()
    timezone_custom = State()
    draw = State()
    exchange = State()
    participate = State()
    confirm = State()


class EditGame(StatesGroup):
    value = State()
    timezone = State()
    timezone_custom = State()


class JoinGame(StatesGroup):
    code = State()


class ProfileForm(StatesGroup):
    name = State()
    wishes = State()
    dislikes = State()


class AnonChat(StatesGroup):
    message = State()


class Exclusion(StatesGroup):
    second = State()


# States that expect a typed answer (anything else gets an "please send text" reply).
TEXT_INPUT_STATES = (
    CreateGame.name,
    CreateGame.budget,
    CreateGame.currency_custom,
    CreateGame.timezone_custom,
    CreateGame.draw,
    CreateGame.exchange,
    EditGame.value,
    EditGame.timezone_custom,
    JoinGame.code,
    ProfileForm.name,
    ProfileForm.wishes,
    ProfileForm.dislikes,
)
