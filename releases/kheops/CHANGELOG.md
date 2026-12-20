## kheops@0.3.0

### Recruitment messages configurable from the dashboard

Everything the recruitment extension writes on Discord now comes from settings edited on the dashboard, with no text left in the code.

- The staff channel message, the candidate DMs (one per step, an empty text sends none), status names and colours are templates with placeholders.
- Each position can have leads, mentioned in the staff message of its applications, on top of fixed member and role mentions.
- Generic routes let the dashboard grow without bot changes: its own values on an application shown in the staff message, its own history events, free DMs to the candidate, free messages in the staff channel, and a preview of the templates.

### Information message kept up to date

- The message sent by `/informations_send` is remembered and rebuilt whenever recruitment settings change: its recruiting section lists the open positions with their number of openings, set per position on the dashboard.
- All its texts can be edited from the dashboard, and the message can be sent or linked from there.
- The `recruiting_num_*` options of `/informations_send` are removed.

## kheops@0.2.0

### Update to Botkit 0.4

Kheops now runs on Botkit 0.4, with typed translations checked at startup and in CI.

### French texts of /informations

The `informations` extension used the `fr-FR` locale, which Discord never sends, so French members saw its English texts. It now uses `fr`.

### Staff recruitment

New `recruitment` extension, replacing the Google Form used to apply to the staff. It has no Discord command: the admin dashboard hosts the public application page and the staff pages, through new `dashboard_api` routes.

- Configurable form: positions (open or closed, primary and/or secondary), shared or position-specific sections, five question types and question images. Options can be marked as expected or to avoid, which gives the staff a score per position.
- Each application keeps a frozen copy of the form it answered, so editing the form never changes existing applications.
- Follow-up: statuses up to an interview and a trial period, assignment to a recruiter, staff-only notes, leaving the staff after being accepted, and a full history of every action.
- A message in a staff channel, refreshed on each status change, and DMs to the candidate at each step.
- Import route for the answers of the previous Google Form.
