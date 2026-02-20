import asyncio
from pathlib import Path
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from config import TOKEN, DB_PATH, NAG_CHECK_INTERVAL_SEC
from db import DB
from messages import pick_message

Path("data").mkdir(exist_ok=True)

if not TOKEN:
    raise RuntimeError("Не найден BOT_TOKEN. Укажи токен в .env")

db = DB(DB_PATH)


# -------------------- Команды --------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db.ensure_user(user_id)
    await update.message.reply_text(
        "👋 Я антипрокрастинатор.\n\n"
        "Команды:\n"
        "/add <минуты> <задача>\n"
        "/list — список задач\n"
        "/done <id>\n"
        "/snooze <id> <мин>\n"
        "/mode soft|normal|hard\n"
        "/stats\n"
    )


async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db.ensure_user(user_id)

    if len(context.args) < 2:
        await update.message.reply_text("Формат: /add <минуты> <текст>")
        return

    try:
        minutes = int(context.args[0])
        if minutes <= 0:
            await update.message.reply_text("Минуты должны быть больше 0")
            return
    except ValueError:
        await update.message.reply_text("Минуты должны быть числом")
        return

    text = " ".join(context.args[1:])
    task_id, _ = db.add_task(user_id, minutes, text)

    await update.message.reply_text(
        f"✅ Задача #{task_id} добавлена\n⏰ Напомню через {minutes} минут"
    )


async def list_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    tasks = db.list_active(user_id)

    if not tasks:
        await update.message.reply_text("Активных задач нет")
        return

    msg = "🗒 Активные задачи:\n"
    for t in tasks:
        msg += f"#{t['id']} — {t['text']} (игнор: {t['nag_level']})\n"

    await update.message.reply_text(msg)


async def done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not context.args:
        await update.message.reply_text("Формат: /done <id>")
        return

    try:
        task_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("ID должен быть числом")
        return

    if db.mark_done(user_id, task_id):
        await update.message.reply_text("🎉 Задача выполнена!")
    else:
        await update.message.reply_text("Задача не найдена")


async def snooze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if len(context.args) < 2:
        await update.message.reply_text("Формат: /snooze <id> <мин>")
        return

    try:
        task_id = int(context.args[0])
        minutes = int(context.args[1])
    except ValueError:
        await update.message.reply_text("ID и минуты должны быть числами")
        return

    if db.snooze(user_id, task_id, minutes):
        await update.message.reply_text(f"⏸ Отложено на {minutes} минут")
    else:
        await update.message.reply_text("Задача не найдена")


async def mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not context.args:
        await update.message.reply_text("Формат: /mode soft|normal|hard")
        return

    m = context.args[0].lower()

    if m not in ("soft", "normal", "hard"):
        await update.message.reply_text("Доступно: soft, normal, hard")
        return

    db.set_mode(user_id, m)
    await update.message.reply_text(f"Режим установлен: {m}")


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    done_c, active_c, max_nag = db.stats(user_id)

    await update.message.reply_text(
        f"📊 Статистика:\n"
        f"Выполнено: {done_c}\n"
        f"Активных: {active_c}\n"
        f"Макс игнор: {max_nag}"
    )


# -------------------- Пинки --------------------

async def nag_job(context: ContextTypes.DEFAULT_TYPE):
    app = context.application

    for task in db.due_tasks():
        user_id = task["user_id"]
        mode_ = db.get_mode(user_id)

        msg = pick_message(mode_, task["nag_level"], task["text"])

        try:
            await app.bot.send_message(
                chat_id=user_id,
                text=msg + f"\n\n/done {task['id']}  или  /snooze {task['id']} 10"
            )
            db.bump_nag(task["id"])
        except Exception:
            pass


# -------------------- Запуск --------------------

async def async_main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add))
    app.add_handler(CommandHandler("list", list_tasks))
    app.add_handler(CommandHandler("done", done))
    app.add_handler(CommandHandler("snooze", snooze))
    app.add_handler(CommandHandler("mode", mode))
    app.add_handler(CommandHandler("stats", stats))

    app.job_queue.run_repeating(nag_job, interval=NAG_CHECK_INTERVAL_SEC, first=5)

    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    stop_event = asyncio.Event()
    try:
        await stop_event.wait()
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


def main():
    asyncio.run(async_main())


if __name__ == "__main__":
    main()