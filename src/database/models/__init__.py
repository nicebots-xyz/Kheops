# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz
from .absence import (
    AVAILABILITY_NOTE_MAX_LENGTH as AVAILABILITY_NOTE_MAX_LENGTH_ABSENCE,
)
from .absence import (
    REASON_MAX_LENGTH as REASON_MAX_LENGTH_ABSENCE,
)
from .absence import (
    Absence,
    AbsenceKind,
    AbsenceSettings,
)
from .announcement import (
    CONTENT_MAX_LENGTH as CONTENT_MAX_LENGTH_ANNOUNCEMENT,
)
from .announcement import (
    FOOTER_MAX_LENGTH as FOOTER_MAX_LENGTH_ANNOUNCEMENT,
)
from .announcement import (
    IMAGE_EXTENSIONS as IMAGE_EXTENSIONS_ANNOUNCEMENT,
)
from .announcement import (
    IMAGE_FILENAME_MAX_LENGTH as IMAGE_FILENAME_MAX_LENGTH_ANNOUNCEMENT,
)
from .announcement import (
    IMAGE_MAX_SIZE as IMAGE_MAX_SIZE_ANNOUNCEMENT,
)
from .announcement import (
    MAX_ALLOWED_ROLES as MAX_ALLOWED_ROLES_ANNOUNCEMENT,
)
from .announcement import (
    MAX_ROLES_TO_MENTION as MAX_ROLES_TO_MENTION_ANNOUNCEMENT,
)
from .announcement import (
    MESSAGE_TEXT_MAX_LENGTH as MESSAGE_TEXT_MAX_LENGTH_ANNOUNCEMENT,
)
from .announcement import (
    TITLE_MAX_LENGTH as TITLE_MAX_LENGTH_ANNOUNCEMENT,
)
from .announcement import (
    Announcement,
    AnnouncementStatus,
    AnnounceSettings,
)
from .auto_react import (
    EMOJI_MAX_LENGTH as EMOJI_MAX_LENGTH_AUTO_REACT,
)
from .auto_react import (
    MAX_RULES_PER_CHANNEL as MAX_RULES_PER_CHANNEL_AUTO_REACT,
)
from .auto_react import (
    AutoReact,
    AutoReactCriterion,
    AutoReactMatchMode,
)
from .channel_note import (
    CONTENT_MAX_LENGTH as CONTENT_MAX_LENGTH_CHANNEL_NOTE,
)
from .channel_note import (
    FOOTER_MAX_LENGTH as FOOTER_MAX_LENGTH_CHANNEL_NOTE,
)
from .channel_note import (
    HEADER_MAX_LENGTH as HEADER_MAX_LENGTH_CHANNEL_NOTE,
)
from .channel_note import (
    SLOTS_PER_DAY as SLOTS_PER_DAY_CHANNEL_NOTE,
)
from .channel_note import (
    SLOTS_PER_WEEK as SLOTS_PER_WEEK_CHANNEL_NOTE,
)
from .channel_note import (
    ChannelNote,
    ChannelNoteEvery,
)
from .dormeur import Dormeur
from .guild import Guild
from .informations import MESSAGE_TEXT_MAX_LENGTH as MESSAGE_TEXT_MAX_LENGTH_INFORMATIONS
from .informations import InformationsMessage, InformationsSection, InformationsTexts
from .recruitment import (
    ACTIVE_STATUSES as ACTIVE_STATUSES_RECRUITMENT,
)
from .recruitment import (
    DECLARED_TENURE_MAX_LENGTH as DECLARED_TENURE_MAX_LENGTH_RECRUITMENT,
)
from .recruitment import (
    EVENT_REASON_MAX_LENGTH as EVENT_REASON_MAX_LENGTH_RECRUITMENT,
)
from .recruitment import (
    IMAGE_EXTENSIONS as IMAGE_EXTENSIONS_RECRUITMENT,
)
from .recruitment import (
    IMAGE_FILENAME_MAX_LENGTH as IMAGE_FILENAME_MAX_LENGTH_RECRUITMENT,
)
from .recruitment import (
    IMAGE_MAX_SIZE as IMAGE_MAX_SIZE_RECRUITMENT,
)
from .recruitment import (
    INTRO_MAX_LENGTH as INTRO_MAX_LENGTH_RECRUITMENT,
)
from .recruitment import (
    MEMBER_NAME_MAX_LENGTH as MEMBER_NAME_MAX_LENGTH_RECRUITMENT,
)
from .recruitment import (
    NOTE_MAX_LENGTH as NOTE_MAX_LENGTH_RECRUITMENT,
)
from .recruitment import (
    ApplicationEventKind,
    ApplicationStatus,
    RecruitmentApplication,
    RecruitmentApplicationEvent,
    RecruitmentApplicationNote,
    RecruitmentImage,
    RecruitmentSettings,
)
from .staff_stats import (
    DEFAULT_ET_SUBSTITUTION_PENALTY,
    StaffMemberRoleOverride,
    StaffMessageEvent,
    StaffQuotaMode,
    StaffRoleQuota,
    StaffStatsSettings,
    StaffVoiceSession,
)
from .user import User

__all__ = [
    "ACTIVE_STATUSES_RECRUITMENT",
    "AVAILABILITY_NOTE_MAX_LENGTH_ABSENCE",
    "CONTENT_MAX_LENGTH_ANNOUNCEMENT",
    "CONTENT_MAX_LENGTH_CHANNEL_NOTE",
    "DECLARED_TENURE_MAX_LENGTH_RECRUITMENT",
    "DEFAULT_ET_SUBSTITUTION_PENALTY",
    "EMOJI_MAX_LENGTH_AUTO_REACT",
    "EVENT_REASON_MAX_LENGTH_RECRUITMENT",
    "FOOTER_MAX_LENGTH_ANNOUNCEMENT",
    "FOOTER_MAX_LENGTH_CHANNEL_NOTE",
    "HEADER_MAX_LENGTH_CHANNEL_NOTE",
    "IMAGE_EXTENSIONS_ANNOUNCEMENT",
    "IMAGE_EXTENSIONS_RECRUITMENT",
    "IMAGE_FILENAME_MAX_LENGTH_ANNOUNCEMENT",
    "IMAGE_FILENAME_MAX_LENGTH_RECRUITMENT",
    "IMAGE_MAX_SIZE_ANNOUNCEMENT",
    "IMAGE_MAX_SIZE_RECRUITMENT",
    "INTRO_MAX_LENGTH_RECRUITMENT",
    "MAX_ALLOWED_ROLES_ANNOUNCEMENT",
    "MAX_ROLES_TO_MENTION_ANNOUNCEMENT",
    "MAX_RULES_PER_CHANNEL_AUTO_REACT",
    "MEMBER_NAME_MAX_LENGTH_RECRUITMENT",
    "MESSAGE_TEXT_MAX_LENGTH_ANNOUNCEMENT",
    "MESSAGE_TEXT_MAX_LENGTH_INFORMATIONS",
    "NOTE_MAX_LENGTH_RECRUITMENT",
    "REASON_MAX_LENGTH_ABSENCE",
    "SLOTS_PER_DAY_CHANNEL_NOTE",
    "SLOTS_PER_WEEK_CHANNEL_NOTE",
    "TITLE_MAX_LENGTH_ANNOUNCEMENT",
    "Absence",
    "AbsenceKind",
    "AbsenceSettings",
    "AnnounceSettings",
    "Announcement",
    "AnnouncementStatus",
    "ApplicationEventKind",
    "ApplicationStatus",
    "AutoReact",
    "AutoReactCriterion",
    "AutoReactMatchMode",
    "ChannelNote",
    "ChannelNoteEvery",
    "Dormeur",
    "Guild",
    "InformationsMessage",
    "InformationsSection",
    "InformationsTexts",
    "RecruitmentApplication",
    "RecruitmentApplicationEvent",
    "RecruitmentApplicationNote",
    "RecruitmentImage",
    "RecruitmentSettings",
    "StaffMemberRoleOverride",
    "StaffMessageEvent",
    "StaffQuotaMode",
    "StaffRoleQuota",
    "StaffStatsSettings",
    "StaffVoiceSession",
    "User",
]
