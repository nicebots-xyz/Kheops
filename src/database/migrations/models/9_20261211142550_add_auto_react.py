# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "autoreact" (
    "id" UUID NOT NULL PRIMARY KEY,
    "channel_id" BIGINT NOT NULL,
    "emoji" VARCHAR(100) NOT NULL,
    "criteria" JSONB NOT NULL,
    "match_mode" VARCHAR(3) NOT NULL DEFAULT 'all',
    "enabled" BOOL NOT NULL DEFAULT True,
    "ignore_bots" BOOL NOT NULL DEFAULT True,
    "include_threads" BOOL NOT NULL DEFAULT False,
    "created_by_id" BIGINT NOT NULL,
    "created_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "guild_id" BIGINT NOT NULL REFERENCES "guild" ("id") ON DELETE CASCADE,
    CONSTRAINT "uid_autoreact_channel_5a1688" UNIQUE ("channel_id", "emoji")
);
CREATE INDEX IF NOT EXISTS "idx_autoreact_channel_89a4b3" ON "autoreact" ("channel_id");
COMMENT ON COLUMN "autoreact"."match_mode" IS 'ALL: all\nANY: any';
COMMENT ON TABLE "autoreact" IS 'A rule reacting with one emoji to the messages of one channel.';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "autoreact";"""


MODELS_STATE = (
    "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"
)
