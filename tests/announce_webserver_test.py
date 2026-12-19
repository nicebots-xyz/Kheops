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


async def _request(app: FastAPI, method: str, path: str, form: dict[str, str]) -> tuple[int, dict[str, object]]:
    """Send a url-encoded form to `app` over ASGI.

    Args:
        app: The app.
        method: The HTTP method.
        path: The path.
        form: The form fields.

    Returns:
        The response status and JSON body.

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
        "query_string": b"",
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
    return cast("int", start["status"]), cast("dict[str, object]", json.loads(chunks))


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
