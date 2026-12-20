---
packages:
  kheops: minor
---

## Recruitment messages configurable from the dashboard

Everything the recruitment extension writes on Discord now comes from settings edited on the dashboard, with no text left in the code.

- The staff channel message, the candidate DMs (one per step, an empty text sends none), status names and colours are templates with placeholders.
- Each position can have leads, mentioned in the staff message of its applications, on top of fixed member and role mentions.
- Generic routes let the dashboard grow without bot changes: its own values on an application shown in the staff message, its own history events, free DMs to the candidate, free messages in the staff channel, and a preview of the templates.

## Information message kept up to date

- The message sent by `/informations_send` is remembered and rebuilt whenever recruitment settings change: its recruiting section lists the open positions with their number of openings, set per position on the dashboard.
- All its texts can be edited from the dashboard, and the message can be sent or linked from there.
- The `recruiting_num_*` options of `/informations_send` are removed.
