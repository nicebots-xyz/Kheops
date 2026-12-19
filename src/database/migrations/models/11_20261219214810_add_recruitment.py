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
        DROP TABLE IF EXISTS "recruitmentsettings";
        DROP TABLE IF EXISTS "recruitmentapplicationevent";
        DROP TABLE IF EXISTS "recruitmentapplicationnote";
        DROP TABLE IF EXISTS "recruitmentimage";
        DROP TABLE IF EXISTS "recruitmentapplication";"""


MODELS_STATE = (
    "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"
    "2doJ1l63l2//B1e45DE="
)
