import random

MESSAGES = {
    "soft": [
        "🙂 Нежное напоминание: {text}",
        "Аккуратно пинаю: {text}",
        "Дружеский пинг: {text}",
    ],
    "normal": [
        "Эй. Пора: {text}",
        "Задача ждёт: {text}",
        "Напоминаю про: {text}",
    ],
    "hard": [
        "Серьёзно? Всё ещё не сделал: {text}",
        "Хватит откладывать. Делай: {text}",
        "Ты снова тянешь время. {text}",
    ],
}

def pick_message(mode: str, nag_level: int, text: str) -> str:
    # чем больше игноришь, тем жёстче
    if nag_level >= 3:
        mode = "hard"
    elif nag_level == 2 and mode == "soft":
        mode = "normal"
    arr = MESSAGES.get(mode, MESSAGES["normal"])
    return random.choice(arr).format(text=text)