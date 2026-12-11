# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "autoreact" (
    "id" UUID NOT NULL PRIMARY KEY,
    "guild_id" BIGINT NOT NULL,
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
    CONSTRAINT "uid_autoreact_channel_5a1688" UNIQUE ("channel_id", "emoji")
);
CREATE INDEX IF NOT EXISTS "idx_autoreact_guild_i_cf3bc4" ON "autoreact" ("guild_id");
CREATE INDEX IF NOT EXISTS "idx_autoreact_channel_89a4b3" ON "autoreact" ("channel_id");
COMMENT ON COLUMN "autoreact"."match_mode" IS 'ALL: all\nANY: any';
COMMENT ON TABLE "autoreact" IS 'A rule reacting with one emoji to the messages of one channel.';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "autoreact";"""


MODELS_STATE = (
    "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"
    "6Sl+IKr+Fem19rZbbN0jxYG11efvwfKrQOVw=="
)
