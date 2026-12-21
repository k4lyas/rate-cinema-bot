import logging
import os
import aiosqlite

from bot.config import DATA_DIR, DATABASE_URL, DB_PATH

logger = logging.getLogger(__name__)

_pg_pool = None


def _use_postgres() -> bool:
    return bool(DATABASE_URL)


async def init_db() -> None:
    """Инициализирует базу данных (PostgreSQL при заданном DATABASE_URL, иначе SQLite)."""
    global _pg_pool

    if _use_postgres():
        import asyncpg

        _pg_pool = await asyncpg.create_pool(dsn=DATABASE_URL, min_size=1, max_size=5)
        async with _pg_pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ratings (
                    user_id BIGINT NOT NULL,
                    media_type TEXT NOT NULL,
                    tmdb_id BIGINT NOT NULL,
                    title TEXT NOT NULL,
                    year TEXT,
                    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 10),
                    updated_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (user_id, media_type, tmdb_id)
                )
                """
            )
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS watchlist (
                    user_id BIGINT NOT NULL,
                    media_type TEXT NOT NULL,
                    tmdb_id BIGINT NOT NULL,
                    title TEXT NOT NULL,
                    year TEXT,
                    added_at TIMESTAMPTZ DEFAULT NOW(),
                    PRIMARY KEY (user_id, media_type, tmdb_id)
                )
                """
            )
        logger.info("База данных: подключён PostgreSQL (DATABASE_URL)")
        return

    os.makedirs(DATA_DIR, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS ratings (
                user_id INTEGER NOT NULL,
                media_type TEXT NOT NULL,
                tmdb_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                year TEXT,
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 10),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, media_type, tmdb_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS watchlist (
                user_id INTEGER NOT NULL,
                media_type TEXT NOT NULL,
                tmdb_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                year TEXT,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, media_type, tmdb_id)
            )
            """
        )
        await db.commit()
    logger.info(f"База данных: локальный SQLite ({DB_PATH})")


async def close_db() -> None:
    global _pg_pool
    if _pg_pool is not None:
        await _pg_pool.close()
        _pg_pool = None


async def get_rating(user_id: int, media_type: str, tmdb_id: int) -> int | None:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            val = await conn.fetchval(
                "SELECT rating FROM ratings WHERE user_id = $1 AND media_type = $2 AND tmdb_id = $3",
                user_id,
                media_type,
                tmdb_id,
            )
            return int(val) if val is not None else None

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT rating FROM ratings WHERE user_id = ? AND media_type = ? AND tmdb_id = ?",
            (user_id, media_type, tmdb_id),
        )
        row = await cursor.fetchone()
        return int(row[0]) if row else None


async def set_rating(
    user_id: int,
    media_type: str,
    tmdb_id: int,
    title: str,
    year: str,
    rating: int,
) -> None:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO ratings (user_id, media_type, tmdb_id, title, year, rating, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, NOW())
                ON CONFLICT(user_id, media_type, tmdb_id) DO UPDATE SET
                    title = EXCLUDED.title,
                    year = EXCLUDED.year,
                    rating = EXCLUDED.rating,
                    updated_at = NOW()
                """,
                user_id,
                media_type,
                tmdb_id,
                title,
                year,
                rating,
            )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO ratings (user_id, media_type, tmdb_id, title, year, rating, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, media_type, tmdb_id) DO UPDATE SET
                title = excluded.title,
                year = excluded.year,
                rating = excluded.rating,
                updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, media_type, tmdb_id, title, year, rating),
        )
        await db.commit()


async def delete_rating(user_id: int, media_type: str, tmdb_id: int) -> None:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM ratings WHERE user_id = $1 AND media_type = $2 AND tmdb_id = $3",
                user_id,
                media_type,
                tmdb_id,
            )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM ratings WHERE user_id = ? AND media_type = ? AND tmdb_id = ?",
            (user_id, media_type, tmdb_id),
        )
        await db.commit()


async def is_in_watchlist(user_id: int, media_type: str, tmdb_id: int) -> bool:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            val = await conn.fetchval(
                "SELECT 1 FROM watchlist WHERE user_id = $1 AND media_type = $2 AND tmdb_id = $3",
                user_id,
                media_type,
                tmdb_id,
            )
            return val is not None

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM watchlist WHERE user_id = ? AND media_type = ? AND tmdb_id = ?",
            (user_id, media_type, tmdb_id),
        )
        return (await cursor.fetchone()) is not None


async def toggle_watchlist(
    user_id: int,
    media_type: str,
    tmdb_id: int,
    title: str,
    year: str,
) -> bool:
    """Переключает статус в 'Буду смотреть'. Возвращает новое состояние (True/False)."""
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            exists = await conn.fetchval(
                "SELECT 1 FROM watchlist WHERE user_id = $1 AND media_type = $2 AND tmdb_id = $3",
                user_id,
                media_type,
                tmdb_id,
            )
            if exists is not None:
                await conn.execute(
                    "DELETE FROM watchlist WHERE user_id = $1 AND media_type = $2 AND tmdb_id = $3",
                    user_id,
                    media_type,
                    tmdb_id,
                )
                return False
            await conn.execute(
                """
                INSERT INTO watchlist (user_id, media_type, tmdb_id, title, year)
                VALUES ($1, $2, $3, $4, $5)
                """,
                user_id,
                media_type,
                tmdb_id,
                title,
                year,
            )
            return True

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM watchlist WHERE user_id = ? AND media_type = ? AND tmdb_id = ?",
            (user_id, media_type, tmdb_id),
        )
        exists = (await cursor.fetchone()) is not None
        if exists:
            await db.execute(
                "DELETE FROM watchlist WHERE user_id = ? AND media_type = ? AND tmdb_id = ?",
                (user_id, media_type, tmdb_id),
            )
            new_state = False
        else:
            await db.execute(
                """
                INSERT INTO watchlist (user_id, media_type, tmdb_id, title, year)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, media_type, tmdb_id, title, year),
            )
            new_state = True
        await db.commit()
        return new_state


async def get_user_ratings(user_id: int) -> list[dict]:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT media_type, tmdb_id, title, year, rating, updated_at
                FROM ratings
                WHERE user_id = $1
                ORDER BY rating DESC, updated_at DESC
                """,
                user_id,
            )
            return [dict(r) for r in rows]

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT media_type, tmdb_id, title, year, rating, updated_at
            FROM ratings
            WHERE user_id = ?
            ORDER BY rating DESC, updated_at DESC
            """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_user_watchlist(user_id: int) -> list[dict]:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT media_type, tmdb_id, title, year, added_at
                FROM watchlist
                WHERE user_id = $1
                ORDER BY added_at DESC
                """,
                user_id,
            )
            return [dict(r) for r in rows]

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT media_type, tmdb_id, title, year, added_at
            FROM watchlist
            WHERE user_id = ?
            ORDER BY added_at DESC
            """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_user_stats(user_id: int) -> dict:
    if _use_postgres():
        async with _pg_pool.acquire() as conn:
            summary = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) AS total,
                    AVG(rating) AS avg_rating,
                    SUM(CASE WHEN media_type = 'movie' THEN 1 ELSE 0 END) AS movies_cnt,
                    SUM(CASE WHEN media_type = 'tv' THEN 1 ELSE 0 END) AS tv_cnt
                FROM ratings
                WHERE user_id = $1
                """,
                user_id,
            )
            watchlist_cnt = await conn.fetchval(
                "SELECT COUNT(*) FROM watchlist WHERE user_id = $1",
                user_id,
            )
            dist_rows = await conn.fetch(
                """
                SELECT rating, COUNT(*) AS cnt
                FROM ratings
                WHERE user_id = $1
                GROUP BY rating
                ORDER BY rating DESC
                """,
                user_id,
            )
            best_row = await conn.fetchrow(
                """
                SELECT title, year, rating, media_type
                FROM ratings
                WHERE user_id = $1
                ORDER BY rating DESC, updated_at DESC
                LIMIT 1
                """,
                user_id,
            )
            worst_row = await conn.fetchrow(
                """
                SELECT title, year, rating, media_type
                FROM ratings
                WHERE user_id = $1
                ORDER BY rating ASC, updated_at DESC
                LIMIT 1
                """,
                user_id,
            )

        return {
            "total": int(summary["total"] or 0),
            "avg": float(summary["avg_rating"]) if summary["avg_rating"] is not None else 0.0,
            "movies": int(summary["movies_cnt"] or 0),
            "tv": int(summary["tv_cnt"] or 0),
            "watchlist": int(watchlist_cnt or 0),
            "distribution": {int(r["rating"]): int(r["cnt"]) for r in dist_rows},
            "best": tuple(best_row) if best_row else None,
            "worst": tuple(worst_row) if worst_row else None,
        }

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT
                COUNT(*),
                AVG(rating),
                SUM(CASE WHEN media_type = 'movie' THEN 1 ELSE 0 END),
                SUM(CASE WHEN media_type = 'tv' THEN 1 ELSE 0 END)
            FROM ratings
            WHERE user_id = ?
            """,
            (user_id,),
        )
        total, avg_rating, movies_cnt, tv_cnt = await cursor.fetchone()

        cursor = await db.execute(
            "SELECT COUNT(*) FROM watchlist WHERE user_id = ?",
            (user_id,),
        )
        (watchlist_cnt,) = await cursor.fetchone()

        cursor = await db.execute(
            """
            SELECT rating, COUNT(*)
            FROM ratings
            WHERE user_id = ?
            GROUP BY rating
            ORDER BY rating DESC
            """,
            (user_id,),
        )
        dist_rows = await cursor.fetchall()

        cursor = await db.execute(
            """
            SELECT title, year, rating, media_type
            FROM ratings
            WHERE user_id = ?
            ORDER BY rating DESC, updated_at DESC
            LIMIT 1
            """,
            (user_id,),
        )
        best = await cursor.fetchone()

        cursor = await db.execute(
            """
            SELECT title, year, rating, media_type
            FROM ratings
            WHERE user_id = ?
            ORDER BY rating ASC, updated_at DESC
            LIMIT 1
            """,
            (user_id,),
        )
        worst = await cursor.fetchone()

    return {
        "total": total or 0,
        "avg": float(avg_rating) if avg_rating is not None else 0.0,
        "movies": movies_cnt or 0,
        "tv": tv_cnt or 0,
        "watchlist": watchlist_cnt or 0,
        "distribution": {int(r): int(c) for r, c in dist_rows},
        "best": best,
        "worst": worst,
    }
