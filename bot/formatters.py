import html


def format_runtime(minutes: int | None) -> str:
    if not minutes or minutes <= 0:
        return "не указан"
    hours, mins = divmod(minutes, 60)
    if hours > 0:
        return f"{hours} ч. {mins} мин."
    return f"{mins} мин."


def format_media_card(
    item: dict,
    user_rating: int | None,
    in_watchlist: bool,
) -> str:
    is_movie = item["media_type"] == "movie"
    emoji = "🎬" if is_movie else "📺"
    kind = "Фильм" if is_movie else "Сериал"

    title = html.escape(item["title"])
    year = html.escape(item["year"])
    original = html.escape(item["original_title"])

    lines = [f"{emoji} <b>{kind}: {title} ({year})</b>"]
    if original and original.lower() != title.lower():
        lines.append(f"<i>{original}</i>")

    lines.append("")
    vote_avg = item["vote_average"]
    vote_count = item["vote_count"]
    lines.append(f"⭐ <b>Рейтинг TMDb:</b> {vote_avg:.1f} / 10 ({vote_count} оценок)")

    if item["genres"]:
        genres_str = html.escape(", ".join(item["genres"]).lower())
        lines.append(f"🎭 <b>Жанр:</b> {genres_str}")

    if is_movie:
        lines.append(f"🕒 <b>Хронометраж:</b> {format_runtime(item.get('runtime'))}")
    else:
        seasons = item.get("number_of_seasons")
        episodes = item.get("number_of_episodes")
        if seasons or episodes:
            parts = []
            if seasons:
                parts.append(f"{seasons} сез.")
            if episodes:
                parts.append(f"{episodes} эп.")
            lines.append(f"🕒 <b>Длительность:</b> {', '.join(parts)}")

    overview = item.get("overview") or "Описание пока отсутствует."
    # Telegram ограничивает подпись к фото до 1024 символов
    if len(overview) > 480:
        overview = overview[:477].rstrip() + "..."
    lines.append("")
    lines.append("📝 <b>Описание:</b>")
    lines.append(html.escape(overview))

    lines.append("________________")
    if user_rating is not None:
        lines.append(f"👤 <b>Ваша оценка:</b> 🌟 {user_rating} / 10")
    else:
        lines.append("👤 <b>Ваша оценка:</b> не оценено")

    wl_text = "✅ Да" if in_watchlist else "❌ Нет"
    lines.append(f"📌 <b>В «Буду смотреть»:</b> {wl_text}")

    return "\n".join(lines)


def format_stats(stats: dict) -> str:
    total = stats["total"]
    watchlist = stats["watchlist"]

    if total == 0:
        return (
            "📊 <b>Моя статистика</b>\n\n"
            "Ты пока не оценил ни одного фильма или сериала.\n"
            f"📌 В «Буду смотреть»: <b>{watchlist}</b>"
        )

    lines = [
        "📊 <b>Моя статистика</b>",
        "",
        f"🎞 Всего оценено: <b>{total}</b> (фильмов: {stats['movies']}, сериалов: {stats['tv']})",
        f"⭐ Средняя оценка: <b>{stats['avg']:.2f} / 10</b>",
        f"📌 В «Буду смотреть»: <b>{watchlist}</b>",
    ]

    if stats["best"]:
        b_title, b_year, b_rating, _ = stats["best"]
        lines.append(
            f"🏆 Лучшая оценка: <b>{html.escape(b_title)} ({b_year})</b> — {b_rating}/10"
        )
    if stats["worst"] and total > 1:
        w_title, w_year, w_rating, _ = stats["worst"]
        lines.append(
            f"📉 Худшая оценка: <b>{html.escape(w_title)} ({w_year})</b> — {w_rating}/10"
        )

    dist = stats["distribution"]
    if dist:
        max_cnt = max(dist.values())
        lines.append("")
        lines.append("📈 <b>Распределение оценок:</b>")
        for score in range(10, 0, -1):
            cnt = dist.get(score, 0)
            if cnt == 0:
                continue
            bar_len = max(1, round((cnt / max_cnt) * 8))
            bar = "🟦" * bar_len
            lines.append(f"<code>{score:>2}/10</code> {bar} {cnt}")

    return "\n".join(lines)
