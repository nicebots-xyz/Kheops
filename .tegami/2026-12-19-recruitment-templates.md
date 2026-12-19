---
packages:
  kheops: minor
---

## Recruitment messages configurable from the dashboard

Everything the recruitment extension writes on Discord now comes from settings edited on the dashboard, with no text left in the code.

- The staff channel message, the candidate DMs (one per step, an empty text sends none), status names and colours are templates with placeholders.
- Each position can have leads, mentioned in the staff message of its applications, on top of fixed member and role mentions.
- Generic routes let the dashboard grow without bot changes: its own values on an application shown in the staff message, its own history events, free DMs to the candidate, free messages in the staff channel, and a preview of the templates.
