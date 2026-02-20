import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "data/bot.db").strip()

# как часто проверять просроченные задачи (сек)
NAG_CHECK_INTERVAL_SEC = int(os.getenv("NAG_CHECK_INTERVAL_SEC", "3"))