# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""HTTP tests for the recruitment dashboard routes, driving the real FastAPI app over raw ASGI."""

import asyncio
import json
from collections.abc import Awaitable, Callable, MutableMapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast

from fastapi import FastAPI
from tortoise import Tortoise
from tortoise_extensions.s3 import MemoryStorage, init_storages

from src.database.models import Guild, RecruitmentSettings
from src.extensions.dashboard_api.auth import require_api_key
from src.extensions.recruitment.webserver import setup_webserver

if TYPE_CHECKING:
    import discord

GUILD_ID = 1
STAFF_CHANNEL_ID = 10
CANDIDATE_ID = 100
NEWCOMER_ID = 101
RECRUITER_ID = 200
LEAD_ID = 300
ROLE_ID = 400
WHY = "Je veux aider la communauté à rester agréable."

type _Message = MutableMapping[str, object]
type _Json = dict[str, object]


@dataclass
class _FakeMessage:
    id: int
    kwargs: dict[str, object] = field(default_factory=dict)
    edits: int = 0

    async def edit(self, **_kwargs: object) -> None:
        self.edits += 1


@dataclass
class _FakeChannel:
    sent: list[_FakeMessage] = field(default_factory=list)

    async def send(self, **kwargs: object) -> _FakeMessage:
        message = _FakeMessage(id=1000 + len(self.sent), kwargs=kwargs)
        self.sent.append(message)
        return message

    async def fetch_message(self, message_id: int) -> _FakeMessage:
        return next(message for message in self.sent if message.id == message_id)


@dataclass
class _FakeUser:
    dms: list[str] = field(default_factory=list)

    async def send(self, text: str, **_kwargs: object) -> None:
        self.dms.append(text)


@dataclass
class _FakeMember:
    joined_at: datetime


@dataclass
class _FakeGuild:
    members: dict[int, _FakeMember]
    role_ids: frozenset[int] = frozenset({ROLE_ID})

    def get_role(self, role_id: int) -> object | None:
        return object() if role_id in self.role_ids else None

    def get_member(self, member_id: int) -> _FakeMember | None:
        return self.members.get(member_id)

    async def fetch_member(self, member_id: int) -> _FakeMember:
        import discord  # noqa: PLC0415 - only needed to raise the error the real client would

        member = self.members.get(member_id)
        if member is None:
            raise discord.NotFound(_FakeResponse(), "Unknown Member")
        return member


class _FakeResponse:
    status: int = 404
    reason: str = "Not Found"


@dataclass
class _FakeBot:
    guild: _FakeGuild
    channel: _FakeChannel = field(default_factory=_FakeChannel)
    user: _FakeUser = field(default_factory=_FakeUser)

    def get_guild(self, _guild_id: int) -> _FakeGuild:
        return self.guild

    def get_partial_messageable(self, _channel_id: int) -> _FakeChannel:
        return self.channel

    def get_user(self, _user_id: int) -> _FakeUser:
        return self.user

    def get_cog(self, _name: str) -> None:
        return None  # the `informations` extension is not loaded


FORM: _Json = {
    "positions": [
        {"id": "modo", "name": "Modérateur"},
        {"id": "twitch", "name": "Modérateur Twitch", "allow_primary": False},
    ],
    "sections": [
        {
            "id": "start",
            "title": "Début",
            "questions": [{"id": "why", "type": "long_text", "label": "Pourquoi ?", "min_length": 30}],
        },
        {
            "id": "s-modo",
            "title": "Modération",
            "position_id": "modo",
            "questions": [
                {
                    "id": "insult",
                    "type": "multi_choice",
                    "label": "Insulte",
                    "options": [
                        {"id": "sanction", "label": "Sanction", "score": 1},
                        {"id": "rules", "label": "Règlement", "score": 1},
                        {"id": "ban", "label": "Ban", "score": -1},
                    ],
                }
            ],
        },
    ],
}


async def _request(app: FastAPI, method: str, path: str, body: _Json | None = None) -> tuple[int, _Json]:
    raw = json.dumps(body).encode() if body is not None else b""
    path, _, query = path.partition("?")
    scope: dict[str, object] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": query.encode(),
        "root_path": "",
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode())],
        "client": ("test", 0),
        "server": ("test", 80),
    }
    sent: list[_Message] = []

    async def receive() -> _Message:
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(message: _Message) -> None:
        sent.append(message)

    await app(scope, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    chunks = b"".join(cast("bytes", m.get("body", b"")) for m in sent if m["type"] == "http.response.body")
    return cast("int", start["status"]), cast("_Json", json.loads(chunks) if chunks else {})


def _run(test: Callable[[FastAPI, _FakeBot], Awaitable[None]]) -> None:
    async def run() -> None:
        await Tortoise.init(db_url="sqlite://:memory:", modules={"models": ["src.database.models"]})
        await Tortoise.generate_schemas()
        init_storages({"models": MemoryStorage()})
        now = datetime.now(tz=UTC)
        bot = _FakeBot(
            guild=_FakeGuild(
                {
                    CANDIDATE_ID: _FakeMember(joined_at=now - timedelta(days=400)),
                    NEWCOMER_ID: _FakeMember(joined_at=now - timedelta(days=2)),
                }
            )
        )
        app = FastAPI()
        setup_webserver(app, cast("discord.Client", cast("object", bot)), {"enabled": True})
        app.dependency_overrides[require_api_key] = lambda: None
        await Guild.create(id=GUILD_ID)
        await RecruitmentSettings.create(
            guild_id=GUILD_ID, is_open=True, staff_channel_id=STAFF_CHANNEL_ID, min_membership_days=30
        )
        try:
            await test(app, bot)
        finally:
            await Tortoise.close_connections()

    asyncio.run(run())


BASE = f"/recruitment/v1/guilds/{GUILD_ID}"


def _submission(member_id: int = CANDIDATE_ID, **extra: object) -> _Json:
    answers: _Json = {"why": WHY, "insult": ["sanction", "rules", "ban"]}
    secondary: list[str] = []
    base: _Json = {
        "member_id": member_id,
        "member_name": "Candidat",
        "primary_position_id": "modo",
        "secondary_position_ids": secondary,
        "answers": answers,
        "age_attested": True,
    }
    return base | extra


def test_full_candidate_flow() -> None:
    async def test(app: FastAPI, bot: _FakeBot) -> None:
        status, saved = await _request(app, "PUT", f"{BASE}/form", FORM)
        assert status == 200
        assert saved["info_message"] == "not_linked"

        status, eligibility = await _request(app, "GET", f"{BASE}/eligibility?member_id={CANDIDATE_ID}")
        assert status == 200
        assert eligibility["eligible"] is True

        status, created = await _request(app, "POST", f"{BASE}/applications", _submission())
        assert status == 201, created
        assert created["status"] == "new"
        assert created["scores"] == {"modo": {"score": 1, "max": 2}}
        assert len(bot.channel.sent) == 1
        assert len(bot.user.dms) == 1

        status, _ = await _request(app, "POST", f"{BASE}/applications", _submission())
        assert status == 409

        app_path = f"{BASE}/applications/{created['id']}"
        status, _ = await _request(app, "POST", f"{app_path}/status", {"actor_id": RECRUITER_ID, "status": "interview"})
        assert status == 400

        interview_at = (datetime.now(tz=UTC) + timedelta(days=3)).isoformat()
        status, detail = await _request(
            app,
            "POST",
            f"{app_path}/status",
            {"actor_id": RECRUITER_ID, "status": "interview", "interview_at": interview_at},
        )
        assert status == 200, detail
        assert detail["status"] == "interview"
        assert len(bot.user.dms) == 2
        assert bot.channel.sent[0].edits == 1

        status, _ = await _request(app, "POST", f"{app_path}/withdraw", {"member_id": RECRUITER_ID})
        assert status == 403
        status, detail = await _request(app, "POST", f"{app_path}/withdraw", {"member_id": CANDIDATE_ID})
        assert status == 200
        assert detail["status"] == "withdrawn"
        kinds = [cast("_Json", event)["kind"] for event in cast("list[object]", detail["events"])]
        assert kinds == ["submitted", "status_changed", "status_changed"]

        status, _ = await _request(app, "POST", f"{app_path}/left-staff", {"actor_id": RECRUITER_ID})
        assert status == 409

    _run(test)


def test_submission_rules() -> None:
    async def test(app: FastAPI, _bot: _FakeBot) -> None:
        await _request(app, "PUT", f"{BASE}/form", FORM)

        status, eligibility = await _request(app, "GET", f"{BASE}/eligibility?member_id={NEWCOMER_ID}")
        assert eligibility["reasons"] == ["too_recent"]
        status, _ = await _request(app, "POST", f"{BASE}/applications", _submission(NEWCOMER_ID))
        assert status == 403

        status, _ = await _request(app, "POST", f"{BASE}/applications", _submission(age_attested=False))
        assert status == 422
        status, body = await _request(
            app, "POST", f"{BASE}/applications", _submission(answers={"why": "court", "insult": ["sanction"]})
        )
        assert status == 422
        assert body["detail"] == {"errors": ["question why: at least 30 characters"]}
        status, _ = await _request(app, "POST", f"{BASE}/applications", _submission(primary_position_id="twitch"))
        assert status == 422

    _run(test)


def test_import_keeps_history() -> None:
    async def test(app: FastAPI, bot: _FakeBot) -> None:
        await _request(app, "PUT", f"{BASE}/form", FORM)
        status, detail = await _request(
            app,
            "POST",
            f"{BASE}/applications/import",
            {
                "actor_id": RECRUITER_ID,
                "member_id": 999,
                "member_name": "Ancien",
                "status": "accepted",
                "primary_position_id": "modo",
                "answers": {"why": "court", "insult": ["sanction"]},
                "submitted_at": "2026-11-09T17:35:53+01:00",
                "declared_tenure": "Plus de 2 ans",
                "note": "Candidature reprise du Google Form, statut reconstitué.",
                "left_staff": True,
            },
        )
        assert status == 201, detail
        assert detail["imported"] is True
        assert detail["left_staff"] is True
        kinds = [cast("_Json", event)["kind"] for event in cast("list[object]", detail["events"])]
        assert kinds == ["imported", "left_staff"]
        assert len(cast("list[object]", detail["notes"])) == 1
        assert bot.channel.sent == []
        assert bot.user.dms == []

        status, listed = await _request(app, "GET", f"{BASE}/applications?status=accepted")
        assert status == 200
        assert len(cast("list[object]", cast("object", listed))) == 1

    _run(test)


def _kinds(detail: _Json) -> list[object]:
    return [cast("_Json", event)["kind"] for event in cast("list[object]", detail["events"])]


def test_templates_and_dashboard_routes() -> None:
    async def test(app: FastAPI, bot: _FakeBot) -> None:
        form = json.loads(json.dumps(FORM))
        form["positions"][0]["lead_ids"] = [LEAD_ID, RECRUITER_ID]
        status, _ = await _request(app, "PUT", f"{BASE}/form", form)
        assert status == 200

        templates: _Json = {
            "staff_message": "Candidature {pseudo}\nAvis : {site_avis}\n{responsables} {mentions}\n{lien}",
            "staff_mention_ids": [RECRUITER_ID],
            "staff_mention_role_ids": [ROLE_ID],
            "status_labels": {"reviewing": "À l'étude"},
            "dms": {"received": "", "reviewing": "{pseudo} : {statut}. {message}"},
        }
        status, body = await _request(app, "PUT", f"{BASE}/templates", templates | {"staff_mention_role_ids": [1]})
        assert status == 422, body
        status, body = await _request(app, "PUT", f"{BASE}/templates", templates | {"staff_message": "{inconnu}"})
        assert status == 422, body
        status, settings = await _request(app, "PUT", f"{BASE}/templates", templates)
        assert status == 200, settings
        saved = cast("_Json", settings["templates"])
        assert cast("_Json", saved["status_labels"])["new"] == "Nouvelle"  # defaults fill the gaps

        status, created = await _request(app, "POST", f"{BASE}/applications", _submission())
        assert status == 201, created
        assert bot.user.dms == []  # the "received" DM is switched off
        assert "allowed_mentions" in bot.channel.sent[0].kwargs
        app_path = f"{BASE}/applications/{created['id']}"

        status, preview = await _request(app, "POST", f"{BASE}/templates/preview", {"templates": templates})
        assert status == 200, preview
        staff_text = cast("str", preview["staff_message"])
        # The site value isn't set yet, so its line is dropped. A lead also in the fixed mentions is pinged once.
        assert "Avis" not in staff_text
        assert staff_text.count(f"<@{RECRUITER_ID}>") == 1
        assert f"<@{LEAD_ID}> <@{RECRUITER_ID}> <@&{ROLE_ID}>" in staff_text
        assert cast("_Json", preview["dms"])["accepted"] is not None

        status, detail = await _request(app, "PUT", f"{app_path}/site-values", {"values": {"avis": "favorable"}})
        assert status == 200, detail
        assert detail["site_values"] == {"avis": "favorable"}
        _, preview = await _request(app, "POST", f"{BASE}/templates/preview", {"templates": templates})
        assert "Avis : favorable" in cast("str", preview["staff_message"])
        status, _ = await _request(app, "PUT", f"{app_path}/site-values", {"values": {"Bad Key": "x"}})
        assert status == 422

        status, detail = await _request(
            app,
            "POST",
            f"{app_path}/status",
            {"actor_id": RECRUITER_ID, "status": "reviewing", "candidate_message": "Merci !"},
        )
        assert status == 200, detail
        assert bot.user.dms == ["Candidat : À l'étude. Merci !"]

        status, sent = await _request(app, "POST", f"{app_path}/dm", {"actor_id": RECRUITER_ID, "content": "Bonjour"})
        assert status == 200
        assert sent == {"sent": True}
        assert bot.user.dms[-1] == "Bonjour"

        status, detail = await _request(
            app, "POST", f"{app_path}/events", {"actor_id": LEAD_ID, "type": "review", "data": {"verdict": "favorable"}}
        )
        assert status == 201, detail
        assert _kinds(detail)[-2:] == ["dm_sent", "site"]

        status, posted = await _request(
            app, "POST", f"{BASE}/staff-messages", {"content": "Rappel", "colour": "#ff0000"}
        )
        assert status == 201, posted
        assert posted["message_id"] is not None

    _run(test)
