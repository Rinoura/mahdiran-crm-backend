# Architectural Assumptions for Open PRD Decisions

Because PRD v0.1 lists five open business decisions (`CRM-DEC-01` to `CRM-DEC-05`), this implementation adopts explicit, easily configurable defaults so v0.1 can run end-to-end without blocking development.

| Decision ID | Open Question | v0.1 Implementation Assumption |
| :--- | :--- | :--- |
| **CRM-DEC-01** | Channels in v1 & phone callers without accounts | v1 supports `web` and `phone` channels only. `CustomerProfile.user_id` is nullable so agents can create profiles for phone-only callers; duplicate phone numbers automatically set `needs_identity_verification=True` for human confirmation. |
| **CRM-DEC-02** | Business hours, priorities & SLA escalation | Configured Iranian working hours in `app/services/sla.py` (Sat-Wed 09:00-17:00, Thu 09:00-13:00, Fri closed). Default SLA targets: Urgent 2h, High 4h, Normal 8h, Low 16h. Overdue cases appear in `/api/v1/reports/overdue`. |
| **CRM-DEC-03** | Authority boundaries for cancel/return/refund | CRM never auto-cancels shipped orders (`under_review_shipped` status). Returns separate `request_status`, `warehouse_inspection_status`, and `refund_status` so each department updates only its authoritative field. |
| **CRM-DEC-04** | Data ownership, access control & attachments | Role-Based Access Control (RBAC) restricts customers to their own cases and public interactions only; internal departments only view referred cases. Attachments are referenced by URI (`evidence_ref`) ready for object storage (S3/MinIO) integration. |
| **CRM-DEC-05** | B2B lead handoff criteria & post-handoff view | Qualified B2B leads set `is_b2b_qualified=True`, `referred_to_b2b=True`, and `outcome=referred_b2b`, keeping credit/contract terms strictly outside CRM. |
