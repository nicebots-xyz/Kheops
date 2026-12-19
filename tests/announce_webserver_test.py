# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""HTTP tests for the announce dashboard routes, driving the real FastAPI app over raw ASGI.

They check that the dashboard can keep calling the routes without `in_container`, which then
defaults to `False`. Requests go straight through ASGI, since no HTTP client is a dependency.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable, MutableMapping
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast
from urllib.parse import urlencode

from fastapi import FastAPI
from tortoise import Tortoise
from tortoise_extensions.s3 import MemoryStorage, init_storages

from src.database.models import Announcement
from src.extensions.announce.webserver import setup_webserver
from src.extensions.dashboard_api.auth import require_api_key
from src.i18n.classes import RawTranslation

if TYPE_CHECKING:
    import discord

    from src.startup.types import ExtensionConfig

GUILD_ID = 1

type _Message = MutableMapping[str, object]


class _FakeBot:
    """Stands in for the bot: no guild is cached, so messages use the default locale."""

    def get_guild(self, _guild_id: int) -> None:
        """Find no guild.

        Args:
            _guild_id: The guild's ID.

        """


def _app() -> FastAPI:
    app = FastAPI()
    config: ExtensionConfig = {"translations": {"signature": RawTranslation({"en-US": "by {author}"})}}
    setup_webserver(app, cast("discord.Client", cast("object", _FakeBot())), config)
    app.dependency_overrides[require_api_key] = lambda: None
    return app


async def _raw_request(
    app: FastAPI, method: str, path: str, form: dict[str, str], query: dict[str, str] | None = None
) -> tuple[int, dict[str, str], object]:
    """Send a url-encoded form to `app` over ASGI.

    Args:
        app: The app.
        method: The HTTP method.
        path: The path.
        form: The form fields.
        query: The query parameters, if any.

    Returns:
        The response status, headers and JSON body.

    """
    body = urlencode(form).encode()
    scope: dict[str, object] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": urlencode(query or {}).encode(),
        "root_path": "",
        "headers": [
            (b"content-type", b"application/x-www-form-urlencoded"),
            (b"content-length", str(len(body)).encode()),
        ],
        "client": ("test", 0),
        "server": ("test", 80),
    }
    sent: list[_Message] = []

    async def receive() -> _Message:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: _Message) -> None:
        sent.append(message)

    await app(scope, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    chunks = b"".join(cast("bytes", m.get("body", b"")) for m in sent if m["type"] == "http.response.body")
    headers = {k.decode(): v.decode() for k, v in cast("list[tuple[bytes, bytes]]", start["headers"])}
    return cast("int", start["status"]), headers, json.loads(chunks)


async def _request(app: FastAPI, method: str, path: str, form: dict[str, str]) -> tuple[int, dict[str, object]]:
    """Send a url-encoded form to `app` over ASGI, expecting a JSON object back.

    Args:
        app: The app.
        method: The HTTP method.
        path: The path.
        form: The form fields.

    Returns:
        The response status and JSON body.

    """
    status, _, body = await _raw_request(app, method, path, form)
    return status, cast("dict[str, object]", body)


async def _list(app: FastAPI, **query: str) -> tuple[int, dict[str, str], list[dict[str, object]]]:
    """List the test guild's announcements.

    Args:
        app: The app.
        **query: The query parameters.

    Returns:
        The response status, headers and JSON body.

    """
    status, headers, body = await _raw_request(app, "GET", f"/announce/v1/guilds/{GUILD_ID}/announcements", {}, query)
    return status, headers, cast("list[dict[str, object]]", body)


def _run(test: Callable[[FastAPI], Awaitable[None]]) -> None:
    async def run() -> None:
        await Tortoise.init(db_url="sqlite://:memory:", modules={"models": ["src.database.models"]})
        await Tortoise.generate_schemas()
        init_storages({"models": MemoryStorage()})
        try:
            await test(_app())
        finally:
            await Announcement.all().delete()
            await Tortoise.close_connections()

    asyncio.run(run())


def _form(**extra: str) -> dict[str, str]:
    scheduled_for = (datetime.now(tz=UTC) + timedelta(days=1)).isoformat()
    return {"channel_id": "2", "title": "Title", "content": "Content", "scheduled_for": scheduled_for} | extra


def test_in_container_is_optional_and_false_by_default() -> None:
    """Test that creating and editing without `in_container` succeeds and leaves it `False`."""

    async def test(app: FastAPI) -> None:
        path = f"/announce/v1/guilds/{GUILD_ID}/announcements"
        status, created = await _request(app, "POST", path, _form(created_by_id="3"))
        assert status == 201, created
        assert created["in_container"] is False

        status, updated = await _request(app, "PUT", f"{path}/{created['id']}", _form())
        assert status == 200, updated
        assert updated["in_container"] is False

    _run(test)


def test_in_container_can_be_set() -> None:
    """Test that `in_container=true` is stored on creation and returned."""

    async def test(app: FastAPI) -> None:
        path = f"/announce/v1/guilds/{GUILD_ID}/announcements"
        status, created = await _request(app, "POST", path, _form(created_by_id="3", in_container="true"))
        assert status == 201, created
        assert created["in_container"] is True

    _run(test)


async def _create_many(app: FastAPI, count: int) -> list[str]:
    """Create scheduled announcements one after the other.

    Args:
        app: The app.
        count: How many to create.

    Returns:
        Their IDs, newest first.

    """
    ids: list[str] = []
    for i in range(count):
        status, created = await _request(
            app, "POST", f"/announce/v1/guilds/{GUILD_ID}/announcements", _form(created_by_id="3", title=f"T{i}")
        )
        assert status == 201, created
        ids.append(cast("str", created["id"]))
    return ids[::-1]


def test_list_without_parameters_is_unchanged() -> None:
    """Test that a bare list call still returns an array of the 10 newest announcements."""

    async def test(app: FastAPI) -> None:
        ids = await _create_many(app, 12)
        status, headers, body = await _list(app)
        assert status == 200, body
        assert [a["id"] for a in body] == ids[:10]
        assert headers["x-total-count"] == "12"
        assert 'rel="next"' in headers["link"]
        assert 'rel="prev"' not in headers["link"]

    _run(test)


def test_list_pages_cover_every_announcement_once() -> None:
    """Test that following `limit`/`offset` pages yields each announcement exactly once, in order."""

    async def test(app: FastAPI) -> None:
        ids = await _create_many(app, 5)
        seen: list[object] = []
        for offset in range(0, 6, 2):
            status, headers, body = await _list(app, limit="2", offset=str(offset))
            assert status == 200, body
            assert headers["x-total-count"] == "5"
            seen.extend(a["id"] for a in body)
        assert seen == ids

        _, headers, body = await _list(app, limit="2", offset="4")
        assert len(body) == 1
        assert headers["link"].endswith('rel="prev"')
        assert "offset=2" in headers["link"]

    _run(test)


def test_list_without_other_page_has_no_link() -> None:
    """Test that a single page sends no `Link` header and an empty guild a zero total."""

    async def test(app: FastAPI) -> None:
        _, headers, body = await _list(app)
        assert body == []
        assert headers["x-total-count"] == "0"
        assert "link" not in headers

    _run(test)


def test_list_rejects_out_of_range_parameters() -> None:
    """Test that a `limit` outside 1..100 or a negative `offset` is a 422."""

    async def test(app: FastAPI) -> None:
        for query in ({"limit": "0"}, {"limit": "101"}, {"offset": "-1"}):
            status, _, _ = await _list(app, **query)
            assert status == 422, query

    _run(test)
