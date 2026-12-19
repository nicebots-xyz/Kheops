# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "recruitmentapplication" (
    "id" UUID NOT NULL PRIMARY KEY,
    "member_id" BIGINT NOT NULL,
    "member_name" VARCHAR(100) NOT NULL,
    "status" VARCHAR(9) NOT NULL DEFAULT 'new',
    "primary_position_id" VARCHAR(64),
    "secondary_position_ids" JSONB NOT NULL,
    "form_snapshot" JSONB NOT NULL,
    "answers" JSONB NOT NULL,
    "scores" JSONB NOT NULL,
    "age_attested" BOOL NOT NULL DEFAULT False,
    "assigned_to_id" BIGINT,
    "interview_at" TIMESTAMPTZ,
    "left_staff" BOOL NOT NULL DEFAULT False,
    "left_staff_at" TIMESTAMPTZ,
    "imported" BOOL NOT NULL DEFAULT False,
    "declared_tenure" VARCHAR(100),
    "staff_channel_id" BIGINT,
    "staff_message_id" BIGINT,
    "submitted_at" TIMESTAMPTZ NOT NULL,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "guild_id" BIGINT NOT NULL REFERENCES "guild" ("id") ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS "idx_recruitment_guild_i_93c4ad" ON "recruitmentapplication" ("guild_id", "member_id");
CREATE INDEX IF NOT EXISTS "idx_recruitment_guild_i_9c27ed" ON "recruitmentapplication" ("guild_id", "status");
COMMENT ON COLUMN "recruitmentapplication"."status" IS 'NEW: new\nREVIEWING: reviewing\nON_HOLD: on_hold\nINTERVIEW: interview\nTRIAL: trial\nACCEPTED: accepted\nREJECTED: rejected\nWITHDRAWN: withdrawn';
        CREATE TABLE IF NOT EXISTS "recruitmentapplicationevent" (
    "id" UUID NOT NULL PRIMARY KEY,
    "kind" VARCHAR(14) NOT NULL,
    "actor_id" BIGINT,
    "data" JSONB NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "application_id" UUID NOT NULL REFERENCES "recruitmentapplication" ("id") ON DELETE CASCADE
);
COMMENT ON COLUMN "recruitmentapplicationevent"."kind" IS 'SUBMITTED: submitted\nIMPORTED: imported\nSTATUS_CHANGED: status_changed\nASSIGNED: assigned\nLEFT_STAFF: left_staff\nDM_FAILED: dm_failed';
        CREATE TABLE IF NOT EXISTS "recruitmentapplicationnote" (
    "id" UUID NOT NULL PRIMARY KEY,
    "author_id" BIGINT NOT NULL,
    "content" VARCHAR(2000) NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "application_id" UUID NOT NULL REFERENCES "recruitmentapplication" ("id") ON DELETE CASCADE
);
COMMENT ON TABLE "recruitmentapplicationnote" IS 'Staff-only comment on an application, never shown to the candidate.';
        CREATE TABLE IF NOT EXISTS "recruitmentimage" (
    "id" UUID NOT NULL PRIMARY KEY,
    "image" VARCHAR(1024),
    "filename" VARCHAR(64) NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "guild_id" BIGINT NOT NULL REFERENCES "guild" ("id") ON DELETE CASCADE
);
COMMENT ON TABLE "recruitmentimage" IS 'An image shown in a question; never deleted so old applications keep rendering.';
        CREATE TABLE IF NOT EXISTS "recruitmentsettings" (
    "id" UUID NOT NULL PRIMARY KEY,
    "is_open" BOOL NOT NULL DEFAULT False,
    "staff_channel_id" BIGINT,
    "min_membership_days" INT NOT NULL DEFAULT 0,
    "dm_enabled" BOOL NOT NULL DEFAULT True,
    "intro" TEXT NOT NULL,
    "form" JSONB NOT NULL,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "guild_id" BIGINT NOT NULL UNIQUE REFERENCES "guild" ("id") ON DELETE CASCADE
);"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "recruitmentimage";
        DROP TABLE IF EXISTS "recruitmentapplicationnote";
        DROP TABLE IF EXISTS "recruitmentapplicationevent";
        DROP TABLE IF EXISTS "recruitmentsettings";
        DROP TABLE IF EXISTS "recruitmentapplication";"""


MODELS_STATE = (
    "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"
    "vTbbZ2grXX7eXb/wEikZj1"
)
