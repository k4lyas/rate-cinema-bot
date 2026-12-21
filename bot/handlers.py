import logging
import traceback
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.db import (
    delete_rating,
    get_rating,
    get_user_ratings,
    get_user_stats,
    get_user_watchlist,
    is_in_watchlist,
    set_rating,
    toggle_watchlist,
)
from bot.formatters import format_media_card, format_stats
from bot.keyboards import (
    build_items_list_keyboard,
    build_main_menu_keyboard,
    build_media_card_keyboard,
    build_rating_keyboard,
)
from bot.tmdb import TMDbClient

logger = logging.getLogger(__name__)
router = Router()
tmdb = TMDbClient()

# Лёгкий кэш последних списков по пользователю (для кнопки «К результатам поиска» / пагинации)
_last_lists: dict[tuple[int, str], list[dict]] = {}
_last_pages: dict[tuple[int, str], int] = {}

MENU_BUTTONS = {
    "🔍 Поиск",
    "⭐ Мои оценки",
    "📌 Буду смотреть",
    "🔥 В тренде",
    "🎲 Случайный фильм",
    "📊 Моя статистика",
}

LIST_TITLES = {
    "search": "🔍 <b>Результаты поиска:</b>",
    "trend": "🔥 <b>В тренде на этой неделе:</b>",
    "ratings": "⭐ <b>Мои оценки:</b>",
    "watchlist": "📌 <b>Буду смотреть:</b>",
}


async def _send_card(
    target: Message,
    user_id: int,
    media_type: str,
    tmdb_id: int,
    back_source: str,
    replace: bool = False,
) -> None:
    item = await tmdb.get_details(media_type, tmdb_id)
    if not item:
        await target.answer("❌ Не удалось загрузить информацию о фильме/сериале.")
        return

    user_rating = await get_rating(user_id, media_type, tmdb_id)
    in_wl = await is_in_watchlist(user_id, media_type, tmdb_id)
    caption = format_media_card(item, user_rating, in_wl)
    kb = build_media_card_keyboard(media_type, tmdb_id, user_rating, in_wl, back_source)

    if replace:
        try:
            if target.photo:
                await target.edit_caption(caption=caption, parse_mode="HTML", reply_markup=kb)
                return
            await target.delete()
        except Exception:
            pass

    if item["poster_url"]:
        await target.answer_photo(
            photo=item["poster_url"],
            caption=caption,
            parse_mode="HTML",
            reply_markup=kb,
        )
    else:
        await target.answer(caption, parse_mode="HTML", reply_markup=kb)


async def _show_list(
    target: Message,
    user_id: int,
    source: str,
    items: list[dict],
    page: int = 0,
    edit: bool = False,
) -> None:
    _last_lists[(user_id, source)] = items
    _last_pages[(user_id, source)] = page

    if not items:
        empty_texts = {
            "search": "😔 По твоему запросу ничего не найдено.",
            "trend": "😔 Не удалось загрузить список трендов.",
            "ratings": "⭐ Ты пока не оценил ни одного фильма или сериала.",
            "watchlist": "📌 Список «Буду смотреть» пока пуст.",
        }
        text = empty_texts.get(source, "Список пуст.")
        if edit and not target.photo:
            await target.edit_text(text, parse_mode="HTML")
        else:
            await target.answer(text, parse_mode="HTML")
        return

    text = f"{LIST_TITLES.get(source, 'Список:')} ({len(items)})"
    kb = build_items_list_keyboard(items, source, page=page)

    if edit:
        if target.photo:
            try:
                await target.delete()
            except Exception:
                pass
            await target.answer(text, parse_mode="HTML", reply_markup=kb)
        else:
            await target.edit_text(text, parse_mode="HTML", reply_markup=kb)
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "🎬 <b>Rate Cinema Bot</b> запущен!\n\n"
        "Напиши название фильма или сериала — или выбери действие в меню ниже.",
        parse_mode="HTML",
        reply_markup=build_main_menu_keyboard(),
    )


@router.message(F.text == "🔍 Поиск")
async def cmd_search_prompt(message: Message):
    await message.answer(
        "🔍 Введи название фильма или сериала (можно на русском или английском):",
        reply_markup=build_main_menu_keyboard(),
    )


@router.message(F.text == "🔥 В тренде")
@router.message(Command("trending"))
async def cmd_trending(message: Message):
    try:
        items = await tmdb.get_trending()
        await _show_list(message, message.from_user.id, "trend", items, page=0)
    except Exception:
        logger.error(traceback.format_exc())
        await message.answer("❌ Не удалось загрузить тренды с TMDb.")


@router.message(F.text == "⭐ Мои оценки")
@router.message(Command("ratings"))
async def cmd_my_ratings(message: Message):
    items = await get_user_ratings(message.from_user.id)
    await _show_list(message, message.from_user.id, "ratings", items, page=0)


@router.message(F.text == "📌 Буду смотреть")
@router.message(Command("watchlist"))
async def cmd_watchlist(message: Message):
    items = await get_user_watchlist(message.from_user.id)
    await _show_list(message, message.from_user.id, "watchlist", items, page=0)


@router.message(F.text == "🎲 Случайный фильм")
@router.message(Command("random"))
async def cmd_random(message: Message):
    try:
        item = await tmdb.get_random_movie()
        if not item:
            await message.answer("😔 Не удалось подобрать случайный фильм, попробуй ещё раз.")
            return
        await _send_card(
            message,
            message.from_user.id,
            item["media_type"],
            item["tmdb_id"],
            back_source="rand",
        )
    except Exception:
        logger.error(traceback.format_exc())
        await message.answer("❌ Ошибка при запросе к TMDb.")


@router.message(F.text == "📊 Моя статистика")
@router.message(Command("stats"))
async def cmd_stats(message: Message):
    stats = await get_user_stats(message.from_user.id)
    await message.answer(format_stats(stats), parse_mode="HTML")


@router.message(F.text & ~F.text.startswith("/") & ~F.text.in_(MENU_BUTTONS))
async def on_text_search(message: Message):
    query = message.text.strip()
    if len(query) < 2:
        await message.answer("Введите хотя бы 2 символа для поиска.")
        return
    try:
        items = await tmdb.search_multi(query)
        await _show_list(message, message.from_user.id, "search", items, page=0)
    except Exception:
        logger.error(traceback.format_exc())
        await message.answer("❌ Ошибка при поиске в TMDb.")


@router.callback_query(F.data.startswith("open:"))
async def on_open_card(callback: CallbackQuery):
    _, media_type, tmdb_id_str, back_source = callback.data.split(":")
    await callback.answer()
    try:
        await _send_card(
            callback.message,
            callback.from_user.id,
            media_type,
            int(tmdb_id_str),
            back_source=back_source,
            replace=True,
        )
    except Exception:
        logger.error(traceback.format_exc())
        await callback.message.answer("❌ Не удалось открыть карточку.")


@router.callback_query(F.data.startswith("rate_menu:"))
async def on_rate_menu(callback: CallbackQuery):
    _, media_type, tmdb_id_str, back_source = callback.data.split(":")
    tmdb_id = int(tmdb_id_str)
    user_rating = await get_rating(callback.from_user.id, media_type, tmdb_id)
    kb = build_rating_keyboard(media_type, tmdb_id, user_rating, back_source)
    await callback.message.edit_reply_markup(reply_markup=kb)
    await callback.answer("Выбери оценку от 1 до 10")


@router.callback_query(F.data.startswith("setrate:"))
async def on_set_rating(callback: CallbackQuery):
    _, media_type, tmdb_id_str, rating_str, back_source = callback.data.split(":")
    tmdb_id, rating = int(tmdb_id_str), int(rating_str)
    try:
        item = await tmdb.get_details(media_type, tmdb_id)
        if item:
            await set_rating(
                callback.from_user.id,
                media_type,
                tmdb_id,
                item["title"],
                item["year"],
                rating,
            )
            await callback.answer(f"Оценка {rating}/10 сохранена!")
            await _send_card(
                callback.message,
                callback.from_user.id,
                media_type,
                tmdb_id,
                back_source=back_source,
                replace=True,
            )
    except Exception:
        logger.error(traceback.format_exc())
        await callback.answer("Ошибка при сохранении оценки", show_alert=True)


@router.callback_query(F.data.startswith("delrate:"))
async def on_delete_rating(callback: CallbackQuery):
    _, media_type, tmdb_id_str, back_source = callback.data.split(":")
    tmdb_id = int(tmdb_id_str)
    await delete_rating(callback.from_user.id, media_type, tmdb_id)
    await callback.answer("Оценка удалена")
    await _send_card(
        callback.message,
        callback.from_user.id,
        media_type,
        tmdb_id,
        back_source=back_source,
        replace=True,
    )


@router.callback_query(F.data.startswith("wl:"))
async def on_toggle_watchlist(callback: CallbackQuery):
    _, media_type, tmdb_id_str, back_source = callback.data.split(":")
    tmdb_id = int(tmdb_id_str)
    try:
        item = await tmdb.get_details(media_type, tmdb_id)
        if item:
            added = await toggle_watchlist(
                callback.from_user.id,
                media_type,
                tmdb_id,
                item["title"],
                item["year"],
            )
            await callback.answer(
                "Добавлено в «Буду смотреть»" if added else "Удалено из «Буду смотреть»"
            )
            await _send_card(
                callback.message,
                callback.from_user.id,
                media_type,
                tmdb_id,
                back_source=back_source,
                replace=True,
            )
    except Exception:
        logger.error(traceback.format_exc())
        await callback.answer("Ошибка при обновлении списка", show_alert=True)


@router.callback_query(F.data.startswith("back:"))
async def on_back_to_list(callback: CallbackQuery):
    source = callback.data.split(":")[1]
    user_id = callback.from_user.id
    await callback.answer()

    if source == "ratings":
        items = await get_user_ratings(user_id)
    elif source == "watchlist":
        items = await get_user_watchlist(user_id)
    else:
        items = _last_lists.get((user_id, source), [])

    page = _last_pages.get((user_id, source), 0)
    await _show_list(callback.message, user_id, source, items, page=page, edit=True)


@router.callback_query(F.data.startswith("page:"))
async def on_page_change(callback: CallbackQuery):
    _, source, page_str = callback.data.split(":")
    page = int(page_str)
    user_id = callback.from_user.id
    await callback.answer()

    if source == "ratings":
        items = await get_user_ratings(user_id)
    elif source == "watchlist":
        items = await get_user_watchlist(user_id)
    else:
        items = _last_lists.get((user_id, source), [])

    await _show_list(callback.message, user_id, source, items, page=page, edit=True)


@router.callback_query(F.data == "random")
async def on_random_callback(callback: CallbackQuery):
    await callback.answer("Подбираю фильм...")
    try:
        item = await tmdb.get_random_movie()
        if not item:
            await callback.message.answer("😔 Не удалось подобрать случайный фильм.")
            return
        await _send_card(
            callback.message,
            callback.from_user.id,
            item["media_type"],
            item["tmdb_id"],
            back_source="rand",
            replace=True,
        )
    except Exception:
        logger.error(traceback.format_exc())
        await callback.message.answer("❌ Ошибка при запросе к TMDb.")


@router.callback_query(F.data == "close")
async def on_close(callback: CallbackQuery):
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass
