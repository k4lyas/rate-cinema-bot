from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.config import ITEMS_PER_PAGE


def build_main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔍 Поиск"), KeyboardButton(text="⭐ Мои оценки")],
            [KeyboardButton(text="📌 Буду смотреть"), KeyboardButton(text="🔥 В тренде")],
            [KeyboardButton(text="🎲 Случайный фильм"), KeyboardButton(text="📊 Моя статистика")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие или введите название...",
    )


def build_media_card_keyboard(
    media_type: str,
    tmdb_id: int,
    user_rating: int | None,
    in_watchlist: bool,
    back_source: str,
) -> InlineKeyboardMarkup:
    rate_text = f"✏️ Ваша оценка: {user_rating}/10" if user_rating else "⭐ Оценить"
    wl_text = "✅ В «Буду смотреть»" if in_watchlist else "📌 Буду смотреть"

    rows = [
        [
            InlineKeyboardButton(
                text=rate_text,
                callback_data=f"rate_menu:{media_type}:{tmdb_id}:{back_source}",
            )
        ],
        [
            InlineKeyboardButton(
                text=wl_text,
                callback_data=f"wl:{media_type}:{tmdb_id}:{back_source}",
            )
        ],
    ]

    if back_source == "rand":
        rows.append(
            [
                InlineKeyboardButton(text="🎲 Другой фильм", callback_data="random"),
                InlineKeyboardButton(text="❌ Закрыть", callback_data="close"),
            ]
        )
    else:
        back_labels = {
            "search": "🔙 К результатам поиска",
            "trend": "🔙 К трендам",
            "ratings": "🔙 К моим оценкам",
            "watchlist": "🔙 К «Буду смотреть»",
        }
        back_btn = InlineKeyboardButton(
            text=back_labels.get(back_source, "🔙 Назад"),
            callback_data=f"back:{back_source}",
        )
        rows.append([back_btn, InlineKeyboardButton(text="❌ Закрыть", callback_data="close")])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_rating_keyboard(
    media_type: str,
    tmdb_id: int,
    user_rating: int | None,
    back_source: str,
) -> InlineKeyboardMarkup:
    row1 = [
        InlineKeyboardButton(
            text=f"{'•' if user_rating == i else ''}{i}",
            callback_data=f"setrate:{media_type}:{tmdb_id}:{i}:{back_source}",
        )
        for i in range(1, 6)
    ]
    row2 = [
        InlineKeyboardButton(
            text=f"{'•' if user_rating == i else ''}{i}",
            callback_data=f"setrate:{media_type}:{tmdb_id}:{i}:{back_source}",
        )
        for i in range(6, 11)
    ]
    rows = [row1, row2]

    if user_rating is not None:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🗑 Удалить оценку",
                    callback_data=f"delrate:{media_type}:{tmdb_id}:{back_source}",
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                text="🔙 Назад к карточке",
                callback_data=f"open:{media_type}:{tmdb_id}:{back_source}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_items_list_keyboard(
    items: list[dict],
    source: str,
    page: int = 0,
) -> InlineKeyboardMarkup:
    start = page * ITEMS_PER_PAGE
    end = start + ITEMS_PER_PAGE
    slice_items = items[start:end]

    rows: list[list[InlineKeyboardButton]] = []
    for item in slice_items:
        emoji = "🎬" if item["media_type"] == "movie" else "📺"
        title = item["title"]
        year = item.get("year", "—")
        rating_suffix = f" — ⭐{item['rating']}" if "rating" in item else ""
        label = f"{emoji} {title} ({year}){rating_suffix}"
        if len(label) > 60:
            label = label[:57] + "..."
        rows.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"open:{item['media_type']}:{item['tmdb_id']}:{source}",
                )
            ]
        )

    nav_row: list[InlineKeyboardButton] = []
    if page > 0:
        nav_row.append(
            InlineKeyboardButton(text="⬅️", callback_data=f"page:{source}:{page - 1}")
        )
    if end < len(items):
        nav_row.append(
            InlineKeyboardButton(text="➡️", callback_data=f"page:{source}:{page + 1}")
        )
    if nav_row:
        rows.append(nav_row)

    rows.append([InlineKeyboardButton(text="❌ Закрыть", callback_data="close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
