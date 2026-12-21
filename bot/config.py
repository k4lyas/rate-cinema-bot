import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

BOT_TOKEN = (os.getenv("BOT_TOKEN") or "").strip()
TMDB_API_KEY = (os.getenv("TMDB_API_KEY") or "").strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN не найден в .env или переменных окружения.")
if not TMDB_API_KEY:
    raise RuntimeError("TMDB_API_KEY не найден в .env или переменных окружения.")

DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "cinema.db")
DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://") :]

LOG_FILE = os.path.join(BASE_DIR, "bot.log")
LOCK_PATH = os.path.join(BASE_DIR, ".cinema_bot.lock")

TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"
TMDB_LANGUAGE = "ru-RU"

ITEMS_PER_PAGE = 8
