# Implementation map

## Requirements and UML

The design comprises the class, use case, object and package diagrams, 20 sequence diagrams and their 20 collaboration counterparts, deployment and component diagrams, four activities and two state charts. This index associates each interaction pair with its implementation. The UML roles share a user record. An active society assignment adds organizer privileges to a student.

| Sequences and collaborations | Use cases and wireframes | Implementation |
| --- | --- | --- |
| 01–03 · Setup, signup and sign-in | UC-01, UC-02 · WF-02A/B | run.py provisions one administrator. core.py controls account validation, salted password hashes, session expiry, logout and routing. |
| 04–06 · Discovery, societies and profile | UC-03, UC-13 · WF-01, 03, 04, 24, 25 | events.py filters by title, date, society and mode. registration.py renders current event details. core.py limits profile updates to the display name. |
| 07–09 · Eligibility, free and digital entry | UC-04, UC-05 · WF-05–07 | registration.py calculates totals, rechecks selections, saves private proof and reserves capacity. |
| 10 · Cash authorization | UC-09 · WF-07, 17, 17A | Both routes converge on authorize and register. The selected organizer is checked on each action. Five failed attempts per organizer and session within 15 minutes block further attempts in that window. |
| 11 · Personal history | UC-06 · WF-08 | Personal records require ownership. Only confirmed students receive the link through their own record while the event is retained as active. |
| 12–14 · Create, correct and delete | UC-07 · WF-09, 11–14 | events.py validates the complete configuration and saves a pending submission. The creator needs an active assignment for correction or deletion. |
| 15–16 · Review and participants | UC-08, UC-10 · WF-15, 16, 18 | registration.py queries society-owned records and limits evidence to authorized pending reviews. |
| 17 · Society details | UC-12 · WF-10 | Assigned organizers can change description and contact only. |
| 18 · Publication | UC-11 · WF-19–21 | The administrator records one decision per submission. Publication confers no payment-review privilege. |
| 19–20 · Society and access control | UC-12 · WF-22, 23 | events.py implements society creation, naming, grants and revocations. Each protected request refreshes assignments. |

## Data and state transitions

- **Events** start Pending. The administrator chooses Approved or Rejected. Discovery lists future, approved, nondeleted events. The event start serves as the end of discovery because the model provides no separate end time. Closed registrations can still be viewed until the event starts.
- **Corrections** are restricted to title, description and instructions. The original wording remains stored. The implementation requires 85% similarity to each original field, preserves numbers and URLs, and requires the creator to attest unchanged meaning. This heuristic can reject legitimate edits or miss a semantic change. Material changes require deletion and a fresh submission. Archived entries retain the previous status and history.
- **Registration** follows the configurable single or multiple selection rule in the functional requirements and UML. The quoted fee is recomputed on submission. A free or cash-confirmed entry is Confirmed. Digital proof creates Awaiting Verification without expiry. Approval keeps the reservation. Rejection releases it while retaining history. Deletion freezes pending reviews too.
- **Capacity** counts nonrejected registrations once per event and once per selected category. SQLite BEGIN IMMEDIATE serializes write transactions. A partial unique index prevents competing active entries. The choices table prevents duplicate category selections. Fees and decisions are saved with the registration transaction.
- **Evidence** is decoded and rewritten under a random file name outside static assets. Normal request failures remove staged files. A server crash between file creation and database commit may leave an unreferenced file. The database and private directory require host-level access controls.
- **Accountability** uses decisions, payments and audit tables. Rejection notes permit up to 500 characters. Reviewers are assigned organizers. Revocation leaves records with the society. Each cash authorization verifies the receiver without modifying the student session.
- **Presentation** uses Jinja, Bootstrap 5.3.3, custom CSS and native browser JavaScript. The combined screens implement the wireframe steps with conditional fields, dialogs and details panels. Event artwork uses a bundled campus illustration. The model has no event-image upload field.

Payment gateways, refunds, self-cancellation, password recovery, identity editing, public administrator creation, chat, attendance scanning and tournament automation are excluded by scope. Response-time targets, concurrency behavior, browser compatibility and usability remain to be evaluated in Project 3.
