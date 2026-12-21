import random
import aiohttp

from bot.config import TMDB_API_KEY, TMDB_BASE_URL, TMDB_IMAGE_BASE, TMDB_LANGUAGE


class TMDbClient:
    """Асинхронный клиент для TMDb API."""

    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=15)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _request(self, endpoint: str, params: dict | None = None) -> dict:
        session = await self._get_session()
        query = {
            "api_key": TMDB_API_KEY,
            "language": TMDB_LANGUAGE,
        }
        if params:
            query.update(params)

        url = f"{TMDB_BASE_URL}{endpoint}"
        async with session.get(url, params=query) as resp:
            resp.raise_for_status()
            return await resp.json()

    @staticmethod
    def _normalize_item(raw: dict, fallback_type: str | None = None) -> dict | None:
        media_type = raw.get("media_type") or fallback_type
        if media_type not in ("movie", "tv"):
            return None

        title = raw.get("title") if media_type == "movie" else raw.get("name")
        original_title = (
            raw.get("original_title")
            if media_type == "movie"
            else raw.get("original_name")
        )
        date_str = (
            raw.get("release_date")
            if media_type == "movie"
            else raw.get("first_air_date")
        ) or ""
        year = date_str[:4] if len(date_str) >= 4 else "—"

        poster_path = raw.get("poster_path")
        genres = [g["name"] for g in raw.get("genres", []) if g.get("name")]

        return {
            "tmdb_id": int(raw["id"]),
            "media_type": media_type,
            "title": title or original_title or "Без названия",
            "original_title": original_title or "",
            "year": year,
            "vote_average": float(raw.get("vote_average") or 0.0),
            "vote_count": int(raw.get("vote_count") or 0),
            "overview": (raw.get("overview") or "").strip(),
            "poster_url": f"{TMDB_IMAGE_BASE}{poster_path}" if poster_path else None,
            "genres": genres,
            "runtime": raw.get("runtime"),
            "number_of_seasons": raw.get("number_of_seasons"),
            "number_of_episodes": raw.get("number_of_episodes"),
        }

    async def search_multi(self, query: str) -> list[dict]:
        data = await self._request(
            "/search/multi",
            params={"query": query, "include_adult": "false", "page": 1},
        )
        items = []
        for raw in data.get("results", []):
            normalized = self._normalize_item(raw)
            if normalized:
                items.append(normalized)
        return items

    async def get_trending(self) -> list[dict]:
        data = await self._request("/trending/all/week", params={"page": 1})
        items = []
        for raw in data.get("results", []):
            normalized = self._normalize_item(raw)
            if normalized:
                items.append(normalized)
        return items

    async def get_details(self, media_type: str, tmdb_id: int) -> dict | None:
        data = await self._request(f"/{media_type}/{tmdb_id}")
        return self._normalize_item(data, fallback_type=media_type)

    async def get_random_movie(self) -> dict | None:
        page = random.randint(1, 20)
        data = await self._request(
            "/discover/movie",
            params={
                "sort_by": "popularity.desc",
                "vote_count.gte": 500,
                "include_adult": "false",
                "page": page,
            },
        )
        results = data.get("results", [])
        if not results:
            return None
        chosen = random.choice(results)
        return await self.get_details("movie", int(chosen["id"]))
