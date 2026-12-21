# Rate Cinema Bot

Telegram-бот для поиска фильмов и сериалов (TMDb), выставления личных оценок и ведения списка «Буду смотреть».

## Возможности
- 🔍 **Поиск** фильмов и сериалов (достаточно написать название в чат)
- ⭐ **Мои оценки** — оценка от 1 до 10, редактирование и удаление
- 📌 **Буду смотреть** — личный watchlist
- 🔥 **В тренде** — популярное на этой неделе по данным TMDb
- 🎲 **Случайный фильм** — подборка популярных фильмов
- 📊 **Моя статистика** — всего оценено, средний балл, распределение оценок, лучший/худший фильм
- Готов к деплою на **Render.com** (встроенный health-check на `/` и `/health` + `.python-version`)

## Структура проекта
```text
├── main.py            # Точка входа (lock, health-check, запуск polling)
├── bot/
│   ├── config.py      # Переменные окружения и настройки
│   ├── db.py          # SQLite (оценки, watchlist, статистика)
│   ├── tmdb.py        # Асинхронный клиент TMDb API
│   ├── formatters.py  # Форматирование карточек и статистики
│   ├── keyboards.py   # Reply- и Inline-клавиатуры
│   └── handlers.py    # Роутер aiogram и обработчики
├── requirements.txt
├── .python-version
└── .env.example
```

## Локальный запуск
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env  # заполни BOT_TOKEN и TMDB_API_KEY
python main.py
```

## Деплой на Render.com
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `python main.py`
- **Environment Variables**: `BOT_TOKEN`, `TMDB_API_KEY`
