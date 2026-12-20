# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

"""HTTP API routes for recruitment, exposed to the dashboard backend.

Mounted under `/recruitment/v1` and protected by the shared `require_api_key` dependency, like
every dashboard route. The dashboard serves both the public application page and the staff pages:
routes taking a `member_id` (eligibility, submit, withdraw) act on behalf of the candidate the
dashboard authenticated with Discord, the others on behalf of a staff member (`actor_id`).
"""

import mimetypes
import re
from datetime import UTC, datetime
from pathlib import PurePath
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

import discord
from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Query, Response, UploadFile, status

from src.database.models import (
    ACTIVE_STATUSES_RECRUITMENT,
    IMAGE_EXTENSIONS_RECRUITMENT,
    IMAGE_FILENAME_MAX_LENGTH_RECRUITMENT,
    IMAGE_MAX_SIZE_RECRUITMENT,
    ApplicationEventKind,
    ApplicationStatus,
    RecruitmentApplication,
    RecruitmentApplicationEvent,
    RecruitmentApplicationNote,
    RecruitmentImage,
    RecruitmentSettings,
)
from src.extensions.dashboard_api.auth import require_api_key
from src.extensions.informations import refresh_informations_message

from .config import RecruitmentConfig
from .logic import (
    FormValidationError,
    build_snapshot,
    choose_positions,
    clean_answers,
    eligibility_reasons,
    eligible_from,
    score_sections,
    visible_sections,
)
from .notify import dm_text, position_names, post_staff_message, send_dm, staff_message_text, sync_staff_message
from .queries import (
    ActiveApplicationError,
    add_event,
    assign_application,
    change_status,
    create_application,
    find_active_application,
    get_or_create_settings,
    import_application,
    load_form,
    mark_left_staff,
)
from .schemas import (
    ApplicationAnswers,
    ApplicationDetail,
    ApplicationImportRequest,
    ApplicationSubmitRequest,
    ApplicationSummary,
    AssignRequest,
    DirectMessageRequest,
    DirectMessageResponse,
    EligibilityResponse,
    EventResponse,
    ImageResponse,
    LeftStaffRequest,
    NoteCreateRequest,
    NoteResponse,
    PositionRef,
    RecruitmentForm,
    RecruitmentTemplates,
    SettingsResponse,
    SettingsUpdateRequest,
    SiteEventRequest,
    SiteValuesRequest,
    StaffMessageRequest,
    StaffMessageResponse,
    StatusUpdateRequest,
    TemplatesPreviewRequest,
    TemplatesPreviewResponse,
    WithdrawRequest,
)

if TYPE_CHECKING:
    from src.startup.types import ExtensionConfig

_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")
_NOT_FOUND = HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")


def _invalid(e: FormValidationError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {"errors": e.errors})


def _position_refs(application: RecruitmentApplication) -> tuple[PositionRef | None, list[PositionRef]]:
    names = position_names(application)

    def ref(position_id: str) -> PositionRef:
        return PositionRef(id=position_id, name=names.get(position_id, position_id))

    primary = ref(application.primary_position_id) if application.primary_position_id else None
    return primary, [ref(pid) for pid in application.secondary_position_ids]


def _summary(application: RecruitmentApplication) -> ApplicationSummary:
    primary, secondary = _position_refs(application)
    return ApplicationSummary(
        id=application.id,
        member_id=application.member_id,
        member_name=application.member_name,
        status=application.status,
        primary_position=primary,
        secondary_positions=secondary,
        scores=application.scores.root,
        assigned_to_id=application.assigned_to_id,
        interview_at=application.interview_at,
        left_staff=application.left_staff,
        left_staff_at=application.left_staff_at,
        imported=application.imported,
        site_values=application.site_values.root,
        staff_channel_id=application.staff_channel_id,
        staff_message_id=application.staff_message_id,
        submitted_at=application.submitted_at,
        updated_at=application.updated_at,
    )


async def _detail(application: RecruitmentApplication) -> ApplicationDetail:
    events = await RecruitmentApplicationEvent.filter(application_id=application.id).order_by("created_at")
    notes = await RecruitmentApplicationNote.filter(application_id=application.id).order_by("created_at")
    return ApplicationDetail(
        **_summary(application).model_dump(),
        form_snapshot=application.form_snapshot,
        answers=application.answers.root,
        age_attested=application.age_attested,
        declared_tenure=application.declared_tenure,
        events=[
            EventResponse(id=e.id, kind=e.kind, actor_id=e.actor_id, data=e.data, created_at=e.created_at)
            for e in events
        ],
        notes=[NoteResponse(id=n.id, author_id=n.author_id, content=n.content, created_at=n.created_at) for n in notes],
    )


def _settings_response(settings: RecruitmentSettings, *, info_message: str | None = None) -> SettingsResponse:
    return SettingsResponse(
        is_open=settings.is_open,
        staff_channel_id=settings.staff_channel_id,
        min_membership_days=settings.min_membership_days,
        dm_enabled=settings.dm_enabled,
        intro=settings.intro,
        form=load_form(settings),
        templates=settings.templates,
        updated_at=settings.updated_at,
        info_message=info_message,
    )


def _sanitize_filename(filename: str) -> str | None:
    path = PurePath(filename.replace("\\", "/"))
    suffix = path.suffix.lower()
    if suffix not in IMAGE_EXTENSIONS_RECRUITMENT:
        return None
    stem = _UNSAFE_FILENAME_CHARS.sub("_", path.stem).strip("_") or "image"
    return stem[: IMAGE_FILENAME_MAX_LENGTH_RECRUITMENT - len(suffix)] + suffix


async def _member(bot: discord.Client, guild_id: int, member_id: int) -> discord.Member | None:
    guild = bot.get_guild(guild_id)
    if guild is None:
        return None
    member = guild.get_member(member_id)
    if member is not None:
        return member
    try:
        return await guild.fetch_member(member_id)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        return None


def setup_webserver(app: FastAPI, bot: discord.Client, config: "ExtensionConfig") -> None:  # noqa: PLR0915 - one router, each route is short
    dashboard_url = str(RecruitmentConfig.model_validate(config).dashboard_url)
    router = APIRouter(prefix="/recruitment/v1", dependencies=[Depends(require_api_key)])

    async def get_application(guild_id: int, application_id: UUID) -> RecruitmentApplication:
        application = await RecruitmentApplication.get_or_none(id=application_id, guild_id=guild_id)
        if application is None:
            raise _NOT_FOUND
        return application

    async def notify_status(
        application: RecruitmentApplication, *, notify: bool, message: str | None = None, actor_id: int | None = None
    ) -> None:
        settings = await get_or_create_settings(application.guild_id)
        await sync_staff_message(bot, application, settings, dashboard_url)
        text = dm_text(application, settings.templates, dashboard_url, message=message)
        if notify and settings.dm_enabled and text is not None:
            await send_dm(bot, application, text, actor_id=actor_id)

    async def refresh_staff_message(application: RecruitmentApplication) -> None:
        await sync_staff_message(bot, application, await get_or_create_settings(application.guild_id), dashboard_url)

    async def saved(settings: RecruitmentSettings) -> SettingsResponse:
        """Answer a settings change, after updating the recruiting section of the information message."""
        result = await refresh_informations_message(bot, settings.guild_id)
        return _settings_response(settings, info_message=result.value)

    # --- Settings and form ---

    @router.get("/guilds/{guild_id}/settings")
    async def get_settings(guild_id: int) -> SettingsResponse:
        return _settings_response(await get_or_create_settings(guild_id))

    @router.put("/guilds/{guild_id}/settings")
    async def update_settings(guild_id: int, payload: SettingsUpdateRequest) -> SettingsResponse:
        guild = bot.get_guild(guild_id)
        if guild is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Guild not found")
        if payload.staff_channel_id is not None and not isinstance(
            guild.get_channel(payload.staff_channel_id), discord.TextChannel
        ):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "staff_channel_id must be a text channel in this guild")
        settings = await get_or_create_settings(guild_id)
        settings.is_open = payload.is_open
        settings.staff_channel_id = payload.staff_channel_id
        settings.min_membership_days = payload.min_membership_days
        settings.dm_enabled = payload.dm_enabled
        settings.intro = payload.intro
        await settings.save(
            update_fields=["is_open", "staff_channel_id", "min_membership_days", "dm_enabled", "intro", "updated_at"]
        )
        return await saved(settings)

    @router.put("/guilds/{guild_id}/form")
    async def update_form(guild_id: int, payload: RecruitmentForm) -> SettingsResponse:
        image_ids = {image_id for s in payload.sections for q in s.questions for image_id in q.image_ids}
        if image_ids:
            known = set(
                await RecruitmentImage.filter(guild_id=guild_id, id__in=list(image_ids)).values_list("id", flat=True)
            )
            missing = image_ids - known
            if missing:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    {"errors": [f"unknown image {i}" for i in sorted(map(str, missing))]},
                )
        settings = await get_or_create_settings(guild_id)
        settings.form = payload
        await settings.save(update_fields=["form", "updated_at"])
        return await saved(settings)

    @router.put("/guilds/{guild_id}/templates")
    async def update_templates(guild_id: int, payload: RecruitmentTemplates) -> SettingsResponse:
        """Replace the staff message, mentions, status names and colours, and DM texts."""
        guild = bot.get_guild(guild_id)
        if guild is not None:
            missing = [role_id for role_id in payload.staff_mention_role_ids if guild.get_role(role_id) is None]
            if missing:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    {"errors": [f"unknown role {role_id}" for role_id in missing]},
                )
        settings = await get_or_create_settings(guild_id)
        settings.templates = payload
        await settings.save(update_fields=["templates", "updated_at"])
        return await saved(settings)

    @router.post("/guilds/{guild_id}/templates/preview")
    async def preview_templates(guild_id: int, payload: TemplatesPreviewRequest) -> TemplatesPreviewResponse:
        """Render templates (not saved) on an application, the most recent one by default. Sends nothing."""
        if payload.application_id is not None:
            application = await get_application(guild_id, payload.application_id)
        else:
            application = await RecruitmentApplication.filter(guild_id=guild_id).order_by("-submitted_at").first()
            if application is None:
                raise _NOT_FOUND
        settings = await get_or_create_settings(guild_id)
        settings.templates = payload.templates  # never saved, only used to render
        dms: dict[str, str | None] = {
            "received": dm_text(application, payload.templates, dashboard_url, submitted=True)
        }
        current = application.status
        try:
            # Render each status's DM on this application, in memory only (never saved).
            for status_value in ApplicationStatus:
                application.status = status_value
                dms[status_value.value] = dm_text(application, payload.templates, dashboard_url)
        finally:
            application.status = current
        return TemplatesPreviewResponse(
            application_id=application.id,
            staff_message=staff_message_text(application, settings, dashboard_url),
            dms=dms,
            info=payload.templates.info.render(
                is_open=settings.is_open,
                positions=settings.form.positions,
                updated_at=discord.utils.format_dt(datetime.now(UTC), "f"),
            ),
        )

    @router.post("/guilds/{guild_id}/images", status_code=status.HTTP_201_CREATED)
    async def upload_image(guild_id: int, image: Annotated[UploadFile, File()]) -> ImageResponse:
        filename = _sanitize_filename(image.filename or "")
        if filename is None:
            accepted = ", ".join(sorted(IMAGE_EXTENSIONS_RECRUITMENT))
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unsupported image type, accepted extensions are {accepted}"
            )
        data = await image.read(IMAGE_MAX_SIZE_RECRUITMENT + 1)
        if len(data) > IMAGE_MAX_SIZE_RECRUITMENT:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Image is larger than {IMAGE_MAX_SIZE_RECRUITMENT} bytes"
            )
        await get_or_create_settings(guild_id)
        record = RecruitmentImage(guild_id=guild_id, filename=filename)
        await record.image.write(data)
        try:
            await record.save()
        except BaseException:
            await record.image.delete()
            raise
        return ImageResponse(id=record.id, filename=record.filename)

    @router.get("/guilds/{guild_id}/images/{image_id}")
    async def get_image(guild_id: int, image_id: UUID) -> Response:
        record = await RecruitmentImage.get_or_none(id=image_id, guild_id=guild_id)
        if record is None or record.image.is_empty:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
        try:
            data = await record.image.read()
        except FileNotFoundError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found") from None
        media_type, _ = mimetypes.guess_type(record.filename)
        return Response(data, media_type=media_type or "application/octet-stream")

    # --- Candidate side ---

    @router.get("/guilds/{guild_id}/eligibility")
    async def get_eligibility(guild_id: int, member_id: int) -> EligibilityResponse:
        settings = await get_or_create_settings(guild_id)
        form = load_form(settings)
        member = await _member(bot, guild_id, member_id)
        joined_at = member.joined_at if member is not None else None
        active = await find_active_application(guild_id, member_id)
        reasons = eligibility_reasons(
            is_open=settings.is_open,
            has_open_position=any(position.is_open for position in form.positions),
            joined_at=joined_at,
            min_membership_days=settings.min_membership_days,
            has_active_application=active is not None,
            now=datetime.now(tz=UTC),
        )
        return EligibilityResponse(
            eligible=not reasons,
            reasons=reasons,
            joined_at=joined_at,
            min_membership_days=settings.min_membership_days,
            eligible_from=eligible_from(joined_at, settings.min_membership_days),
            active_application_id=active.id if active is not None else None,
        )

    @router.post("/guilds/{guild_id}/applications", status_code=status.HTTP_201_CREATED)
    async def submit_application(guild_id: int, payload: ApplicationSubmitRequest) -> ApplicationDetail:
        settings = await get_or_create_settings(guild_id)
        if not settings.is_open:
            raise HTTPException(status.HTTP_409_CONFLICT, "Recruitment is closed")
        member = await _member(bot, guild_id, payload.member_id)
        if member is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only members of the guild can apply")
        threshold = eligible_from(member.joined_at, settings.min_membership_days)
        if threshold is None or threshold > datetime.now(tz=UTC):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Member joined too recently to apply")
        if not payload.age_attested:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {"errors": ["age must be attested"]})
        form = load_form(settings)
        try:
            primary, secondaries = choose_positions(form, payload.primary_position_id, payload.secondary_position_ids)
            positions = [p for p in (primary, *secondaries) if p is not None]
            sections = visible_sections(form, {p.id for p in positions})
            answers = clean_answers(sections, payload.answers)
        except FormValidationError as e:
            raise _invalid(e) from e
        try:
            application = await create_application(
                guild_id=guild_id,
                member_id=payload.member_id,
                member_name=payload.member_name,
                primary_position_id=payload.primary_position_id,
                secondary_position_ids=payload.secondary_position_ids,
                form_snapshot=build_snapshot(positions, sections),
                answers=ApplicationAnswers(answers),
                scores=score_sections(sections, answers),
                age_attested=True,
            )
        except ActiveApplicationError as e:
            raise HTTPException(
                status.HTTP_409_CONFLICT, f"Member already has active application {e.existing.id}"
            ) from e
        await sync_staff_message(bot, application, settings, dashboard_url)
        text = dm_text(application, settings.templates, dashboard_url, submitted=True)
        if settings.dm_enabled and text is not None:
            await send_dm(bot, application, text)
        return await _detail(application)

    @router.post("/guilds/{guild_id}/applications/{application_id}/withdraw")
    async def withdraw_application(guild_id: int, application_id: UUID, payload: WithdrawRequest) -> ApplicationDetail:
        application = await get_application(guild_id, application_id)
        if application.member_id != payload.member_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the candidate can withdraw their application")
        if application.status not in ACTIVE_STATUSES_RECRUITMENT:
            raise HTTPException(status.HTTP_409_CONFLICT, "Application is already closed")
        await change_status(application, ApplicationStatus.WITHDRAWN, actor_id=payload.member_id)
        # Sends the "withdrawn" DM if the dashboard set one (empty by default).
        await notify_status(application, notify=True)
        return await _detail(application)

    # --- Staff side ---

    @router.get("/guilds/{guild_id}/applications")
    async def list_applications(
        guild_id: int,
        status_filter: Annotated[list[ApplicationStatus] | None, Query(alias="status")] = None,
        member_id: int | None = None,
        assigned_to_id: int | None = None,
    ) -> list[ApplicationSummary]:
        query = RecruitmentApplication.filter(guild_id=guild_id)
        if status_filter:
            query = query.filter(status__in=status_filter)
        if member_id is not None:
            query = query.filter(member_id=member_id)
        if assigned_to_id is not None:
            query = query.filter(assigned_to_id=assigned_to_id)
        return [_summary(application) for application in await query.order_by("-submitted_at")]

    @router.get("/guilds/{guild_id}/applications/{application_id}")
    async def get_application_route(guild_id: int, application_id: UUID) -> ApplicationDetail:
        return await _detail(await get_application(guild_id, application_id))

    @router.post("/guilds/{guild_id}/applications/{application_id}/status")
    async def update_status(guild_id: int, application_id: UUID, payload: StatusUpdateRequest) -> ApplicationDetail:
        application = await get_application(guild_id, application_id)
        if payload.status == ApplicationStatus.WITHDRAWN:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only the candidate can withdraw an application")
        if payload.status == ApplicationStatus.INTERVIEW and payload.interview_at is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "interview_at is required for an interview")
        if payload.status == application.status and payload.status != ApplicationStatus.INTERVIEW:
            raise HTTPException(status.HTTP_409_CONFLICT, "Application already has this status")
        await change_status(
            application,
            payload.status,
            actor_id=payload.actor_id,
            interview_at=payload.interview_at,
            reason=payload.reason,
            candidate_message=payload.candidate_message,
        )
        await notify_status(
            application, notify=payload.notify, message=payload.candidate_message, actor_id=payload.actor_id
        )
        return await _detail(application)

    @router.post("/guilds/{guild_id}/applications/{application_id}/assign")
    async def assign(guild_id: int, application_id: UUID, payload: AssignRequest) -> ApplicationDetail:
        application = await get_application(guild_id, application_id)
        if payload.assigned_to_id == application.assigned_to_id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Application is already assigned this way")
        await assign_application(application, payload.assigned_to_id, actor_id=payload.actor_id)
        await refresh_staff_message(application)  # for `{assigne}`
        return await _detail(application)

    @router.post("/guilds/{guild_id}/applications/{application_id}/notes", status_code=status.HTTP_201_CREATED)
    async def add_note(guild_id: int, application_id: UUID, payload: NoteCreateRequest) -> NoteResponse:
        application = await get_application(guild_id, application_id)
        note = await RecruitmentApplicationNote.create(
            application_id=application.id, author_id=payload.author_id, content=payload.content
        )
        return NoteResponse(id=note.id, author_id=note.author_id, content=note.content, created_at=note.created_at)

    @router.post("/guilds/{guild_id}/applications/{application_id}/left-staff")
    async def left_staff(guild_id: int, application_id: UUID, payload: LeftStaffRequest) -> ApplicationDetail:
        application = await get_application(guild_id, application_id)
        if application.status != ApplicationStatus.ACCEPTED:
            raise HTTPException(status.HTTP_409_CONFLICT, "Only an accepted application can be marked as left")
        if application.left_staff:
            raise HTTPException(status.HTTP_409_CONFLICT, "Already marked as left the staff")
        await mark_left_staff(application, actor_id=payload.actor_id, left_at=payload.left_at, reason=payload.reason)
        await notify_status(application, notify=False)
        return await _detail(application)

    @router.put("/guilds/{guild_id}/applications/{application_id}/site-values")
    async def set_site_values(guild_id: int, application_id: UUID, payload: SiteValuesRequest) -> ApplicationDetail:
        """Replace the dashboard's own values on an application and refresh its staff message."""
        application = await get_application(guild_id, application_id)
        application.site_values = payload.values
        await application.save(update_fields=["site_values", "updated_at"])
        await refresh_staff_message(application)
        return await _detail(application)

    @router.post("/guilds/{guild_id}/applications/{application_id}/staff-message/refresh")
    async def refresh_message(guild_id: int, application_id: UUID) -> ApplicationDetail:
        """Re-render the staff message with the current settings (posting it if it was never sent)."""
        application = await get_application(guild_id, application_id)
        await refresh_staff_message(application)
        return await _detail(application)

    @router.post("/guilds/{guild_id}/applications/{application_id}/dm")
    async def direct_message(
        guild_id: int, application_id: UUID, payload: DirectMessageRequest
    ) -> DirectMessageResponse:
        """Send the candidate a free DM written on the dashboard, recorded in the history."""
        application = await get_application(guild_id, application_id)
        sent = await send_dm(bot, application, payload.content, actor_id=payload.actor_id)
        if sent:
            await add_event(
                application, ApplicationEventKind.DM_SENT, actor_id=payload.actor_id, data={"content": payload.content}
            )
        return DirectMessageResponse(sent=sent)

    @router.post("/guilds/{guild_id}/applications/{application_id}/events", status_code=status.HTTP_201_CREATED)
    async def site_event(guild_id: int, application_id: UUID, payload: SiteEventRequest) -> ApplicationDetail:
        """Record an event of the dashboard's own (`data.type` holds its name) in the history."""
        application = await get_application(guild_id, application_id)
        await add_event(
            application,
            ApplicationEventKind.SITE,
            actor_id=payload.actor_id,
            data={**payload.data, "type": payload.type},
        )
        return await _detail(application)

    @router.post("/guilds/{guild_id}/staff-messages", status_code=status.HTTP_201_CREATED)
    async def staff_message(guild_id: int, payload: StaffMessageRequest) -> StaffMessageResponse:
        """Post a free message in the staff channel (reminders, summaries). `message_id` is null on failure."""
        settings = await get_or_create_settings(guild_id)
        if settings.staff_channel_id is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "No staff channel set")
        return StaffMessageResponse(
            message_id=await post_staff_message(bot, settings, payload.content, colour=payload.colour)
        )

    @router.post("/guilds/{guild_id}/applications/import", status_code=status.HTTP_201_CREATED)
    async def import_route(guild_id: int, payload: ApplicationImportRequest) -> ApplicationDetail:
        """Bring over one application from the previous Google Form. No DM and no staff message."""
        if payload.status == ApplicationStatus.WITHDRAWN:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "An imported application can't be withdrawn")
        if payload.left_staff and payload.status != ApplicationStatus.ACCEPTED:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only an accepted application can be marked as left")
        form = load_form(await get_or_create_settings(guild_id))
        try:
            primary, secondaries = choose_positions(
                form, payload.primary_position_id, payload.secondary_position_ids, require_open=False
            )
            positions = [p for p in (primary, *secondaries) if p is not None]
            sections = visible_sections(form, {p.id for p in positions})
            answers = clean_answers(sections, payload.answers, strict=False)
        except FormValidationError as e:
            raise _invalid(e) from e
        application = await import_application(
            guild_id=guild_id,
            actor_id=payload.actor_id,
            member_id=payload.member_id,
            member_name=payload.member_name,
            status=payload.status,
            primary_position_id=payload.primary_position_id,
            secondary_position_ids=payload.secondary_position_ids,
            form_snapshot=build_snapshot(positions, sections),
            answers=ApplicationAnswers(answers),
            scores=score_sections(sections, answers),
            submitted_at=payload.submitted_at,
            declared_tenure=payload.declared_tenure,
            note=payload.note,
            left_staff=payload.left_staff,
            left_staff_at=payload.left_staff_at,
        )
        return await _detail(application)

    app.include_router(router)


__all__ = ("setup_webserver",)
