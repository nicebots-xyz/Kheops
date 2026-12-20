# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""Recruitment DB queries.

Creating an application goes through a Postgres advisory lock scoped to (guild_id, member_id), the
same way `absence` does, so two submissions landing at once can't both pass the "one active
application per member" check.
"""

from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import cast

from tortoise.backends.base.client import BaseDBAsyncClient
from tortoise.transactions import in_transaction  # pyright: ignore[reportUnknownVariableType]

from src.database.models import (
    ACTIVE_STATUSES_RECRUITMENT,
    ApplicationEventKind,
    ApplicationStatus,
    Guild,
    RecruitmentApplication,
    RecruitmentApplicationEvent,
    RecruitmentApplicationNote,
    RecruitmentSettings,
)

from .schemas import ApplicationAnswers, ApplicationScores, FormSnapshot, RecruitmentForm


class ActiveApplicationError(Exception):
    """Raised when the member already has an application still being processed."""

    existing: RecruitmentApplication

    def __init__(self, existing: RecruitmentApplication) -> None:
        super().__init__(f"Member already has active application {existing.id}")
        self.existing = existing


def _transaction() -> AbstractAsyncContextManager[BaseDBAsyncClient]:
    """Tortoise's `in_transaction`, with the connection type its stubs leave unknown."""
    return cast("AbstractAsyncContextManager[BaseDBAsyncClient]", in_transaction())


async def get_or_create_settings(guild_id: int) -> RecruitmentSettings:
    """Fetch (or create) a guild's recruitment settings, ensuring the `Guild` row they FK to exists."""
    await Guild.get_or_create(id=guild_id)
    settings, _ = await RecruitmentSettings.get_or_create(guild_id=guild_id)
    return settings


def load_form(settings: RecruitmentSettings) -> RecruitmentForm:
    return settings.form


async def find_active_application(
    guild_id: int, member_id: int, *, using_db: BaseDBAsyncClient | None = None
) -> RecruitmentApplication | None:
    query = RecruitmentApplication.filter(
        guild_id=guild_id, member_id=member_id, status__in=list(ACTIVE_STATUSES_RECRUITMENT)
    )
    if using_db is not None:
        query = query.using_db(using_db)
    return await query.order_by("-submitted_at").first()


async def _lock_member(conn: BaseDBAsyncClient, guild_id: int, member_id: int) -> None:
    # Production runs on Postgres only, the tests' in-memory SQLite has no advisory locks.
    if conn.capabilities.dialect != "postgres":
        return
    await conn.execute_query(
        "SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", [f"recruitment:{guild_id}:{member_id}"]
    )


async def add_event(
    application: RecruitmentApplication,
    kind: ApplicationEventKind,
    *,
    actor_id: int | None,
    data: dict[str, str | None] | None = None,
    using_db: BaseDBAsyncClient | None = None,
) -> RecruitmentApplicationEvent:
    return await RecruitmentApplicationEvent.create(
        application_id=application.id, kind=kind, actor_id=actor_id, data=data or {}, using_db=using_db
    )


async def create_application(
    *,
    guild_id: int,
    member_id: int,
    member_name: str,
    primary_position_id: str | None,
    secondary_position_ids: list[str],
    form_snapshot: FormSnapshot,
    answers: ApplicationAnswers,
    scores: ApplicationScores,
    age_attested: bool,
) -> RecruitmentApplication:
    """Create a candidate's application.

    Raises:
        ActiveApplicationError: If the member already has an application still being processed.

    """
    async with _transaction() as conn:
        await Guild.get_or_create(id=guild_id, using_db=conn)
        await _lock_member(conn, guild_id, member_id)
        existing = await find_active_application(guild_id, member_id, using_db=conn)
        if existing is not None:
            raise ActiveApplicationError(existing)
        application = await RecruitmentApplication.create(
            guild_id=guild_id,
            member_id=member_id,
            member_name=member_name,
            primary_position_id=primary_position_id,
            secondary_position_ids=secondary_position_ids,
            form_snapshot=form_snapshot,
            answers=answers,
            scores=scores,
            age_attested=age_attested,
            submitted_at=datetime.now(tz=UTC),
            using_db=conn,
        )
        await add_event(application, ApplicationEventKind.SUBMITTED, actor_id=member_id, using_db=conn)
    return application


async def import_application(
    *,
    guild_id: int,
    actor_id: int,
    member_id: int,
    member_name: str,
    status: ApplicationStatus,
    primary_position_id: str | None,
    secondary_position_ids: list[str],
    form_snapshot: FormSnapshot,
    answers: ApplicationAnswers,
    scores: ApplicationScores,
    submitted_at: datetime,
    declared_tenure: str | None,
    note: str | None,
    left_staff_at: datetime | None,
    left_staff: bool,
) -> RecruitmentApplication:
    """Store an application from the previous Google Form as is, without the one-active check."""
    async with _transaction() as conn:
        await Guild.get_or_create(id=guild_id, using_db=conn)
        application = await RecruitmentApplication.create(
            guild_id=guild_id,
            member_id=member_id,
            member_name=member_name,
            status=status,
            primary_position_id=primary_position_id,
            secondary_position_ids=secondary_position_ids,
            form_snapshot=form_snapshot,
            answers=answers,
            scores=scores,
            # The Google Form only stated the age requirement, nobody ticked anything.
            age_attested=False,
            imported=True,
            declared_tenure=declared_tenure,
            left_staff=left_staff,
            left_staff_at=left_staff_at,
            submitted_at=submitted_at,
            using_db=conn,
        )
        await add_event(
            application,
            ApplicationEventKind.IMPORTED,
            actor_id=actor_id,
            data={"status": status.value},
            using_db=conn,
        )
        if left_staff:
            data: dict[str, str | None] = {"left_at": left_staff_at.isoformat()} if left_staff_at else {}
            await add_event(application, ApplicationEventKind.LEFT_STAFF, actor_id=actor_id, data=data, using_db=conn)
        if note:
            await RecruitmentApplicationNote.create(
                application_id=application.id, author_id=actor_id, content=note, using_db=conn
            )
    return application


async def change_status(
    application: RecruitmentApplication,
    status: ApplicationStatus,
    *,
    actor_id: int | None,
    interview_at: datetime | None = None,
    reason: str | None = None,
    candidate_message: str | None = None,
) -> None:
    """Move an application to `status`, recording who did it and why in its history."""
    previous = application.status
    async with _transaction() as conn:
        application.status = status
        fields = ["status", "updated_at"]
        if status == ApplicationStatus.INTERVIEW:
            application.interview_at = interview_at
            fields.append("interview_at")
        await application.save(using_db=conn, update_fields=fields)
        data: dict[str, str | None] = {"from": previous.value, "to": status.value}
        if reason:
            data["reason"] = reason
        if candidate_message:
            data["candidate_message"] = candidate_message
        if status == ApplicationStatus.INTERVIEW and interview_at is not None:
            data["interview_at"] = interview_at.isoformat()
        await add_event(application, ApplicationEventKind.STATUS_CHANGED, actor_id=actor_id, data=data, using_db=conn)


async def assign_application(application: RecruitmentApplication, assigned_to_id: int | None, *, actor_id: int) -> None:
    previous = application.assigned_to_id
    async with _transaction() as conn:
        application.assigned_to_id = assigned_to_id
        await application.save(using_db=conn, update_fields=["assigned_to_id", "updated_at"])
        await add_event(
            application,
            ApplicationEventKind.ASSIGNED,
            actor_id=actor_id,
            data={"from": str(previous) if previous else None, "to": str(assigned_to_id) if assigned_to_id else None},
            using_db=conn,
        )


async def mark_left_staff(
    application: RecruitmentApplication, *, actor_id: int, left_at: datetime | None, reason: str | None
) -> None:
    """Record that an accepted candidate left the staff, keeping the application itself accepted."""
    async with _transaction() as conn:
        application.left_staff = True
        application.left_staff_at = left_at
        await application.save(using_db=conn, update_fields=["left_staff", "left_staff_at", "updated_at"])
        data: dict[str, str | None] = {}
        if left_at is not None:
            data["left_at"] = left_at.isoformat()
        if reason:
            data["reason"] = reason
        await add_event(application, ApplicationEventKind.LEFT_STAFF, actor_id=actor_id, data=data, using_db=conn)


__all__ = (
    "ActiveApplicationError",
    "add_event",
    "assign_application",
    "change_status",
    "create_application",
    "find_active_application",
    "get_or_create_settings",
    "import_application",
    "load_form",
    "mark_left_staff",
)
