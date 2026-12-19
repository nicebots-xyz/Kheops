---
packages:
  kheops: minor
---

## Staff recruitment

New `recruitment` extension, replacing the Google Form used to apply to the staff. It has no Discord command: the admin dashboard hosts the public application page and the staff pages, through new `dashboard_api` routes.

- Configurable form: positions (open or closed, primary and/or secondary), shared or position-specific sections, five question types and question images. Options can be marked as expected or to avoid, which gives the staff a score per position.
- Each application keeps a frozen copy of the form it answered, so editing the form never changes existing applications.
- Follow-up: statuses up to an interview and a trial period, assignment to a recruiter, staff-only notes, leaving the staff after being accepted, and a full history of every action.
- A message in a staff channel, refreshed on each status change, and DMs to the candidate at each step.
- Import route for the answers of the previous Google Form.
