# GYM MONITOR — PRD

## Original problem statement
Build a production-ready, mobile-responsive full-stack gym management app "GYM MONITOR" with two roles:
USER/CUSTOMER (discover gyms, join via membership request, membership card, fee history, community issue
feed, profile) and ADMIN/GYM OWNER (dashboard with stats + charts, membership requests, member
management, manual payment recording, issue management, reports, gym profile, notifications).
Requirements included full auth (register/login/logout/forgot/reset, email & phone login, role selection
with owner verification), multi-gym support with strict data isolation, automatic expiry/fee calculations,
configurable reminders, in-app notifications, demo data, security (hashing, RBAC, protected APIs,
rate limiting, secure uploads) and gateway-ready payment structure.

## User choices (explicit)
- Auth: JWT (email/phone + password) **and** Emergent-managed Google login
- Payments: manual recording by admin only (structured for Stripe/Razorpay later)
- Uploads: real file uploads via Emergent object storage
- Notifications: in-app + email (Emergent-managed Resend)
- Currency: INR (₹); Dark theme, user-friendly

## Architecture
- Backend: FastAPI (`/app/backend`) — `core.py` (db, JWT/bcrypt auth, RBAC helpers, membership math,
  object storage, Resend email), `routes_auth.py`, `routes_app.py`, `seed.py`, `server.py`.
- Frontend: React + Tailwind + shadcn/ui + recharts. `AuthContext`, `UserLayout` (bottom nav on mobile),
  `AdminLayout` (sidebar + gym switcher), pages under `src/pages` and `src/pages/admin`.
- DB: MongoDB collections — users, sessions, password_reset_tokens, login_attempts, gyms (with embedded
  membership plans), memberships, membership_requests, payments, posts, comments, notifications,
  recently_viewed, files. All ids are uuid strings; no ObjectId leaks.
- Auth transport: Bearer token in `localStorage` (`gm_token`); httpOnly cookies also set for API clients.
  Ingress returns `Access-Control-Allow-Origin: *`, so credentialed cookie requests are not used by the SPA.

## Implemented (2026-06)
- Auth: register (role user/admin, owner code `GYMOWNER2026`), email/phone login, logout, forgot/reset
  password (emailed link), refresh, profile update, Google session exchange, login lockout after 5 fails.
- User: gym discovery with name/location search + nearby/popular tabs + recently viewed, gym details
  (photos, facilities, equipment, weekly schedule, plans, maps link), join gym request flow, membership
  card with days remaining / display status, payments page with receipt dialog + download, community feed
  (post with photo, like, comment, confirm, report), profile with photo upload.
- Admin: dashboard stats + monthly collection bar chart + plan performance pie, expiring/due alert panels,
  requests accept/reject (auto expiry calculation + notifications + email), members table with search and
  Active/Expired/Due/Expiring/New filters and actions (view, call, mail, record payment, extend, suspend,
  delete), payments page with manual recording (Cash/UPI/Bank/Card/Online), issues management with
  status + response, reports with Today/Week/Month/Last month/Custom ranges and charts, gym profile
  editor (branding, uploads, facilities/equipment/rules/schedule, plans, reminder days), multi-gym switcher.
- Notifications: in-app bell with unread count and mark-all-read for both roles, plus transactional emails.
- Demo data: FitZone Fitness Center + Iron Temple Gym, 5 members across statuses, payments, 3 community
  posts with comments, pending request, notifications.
- Testing: iteration 1 26/26 backend tests, iteration 2 login role selector 8/8, iteration 3 30/30 backend
  plus feed/notice flows — all passing.
- Home feed + owner notices (2026-06): owners post NOTICE announcements from admin Issues (notifies all
  members); member Home has a Feed / Discover toggle with an Instagram-style feed (`GET /api/me/feed`) of
  owner notices + member issues with like, comment, confirm and report; shared `PostCard` / `PostComposer`
  components power Home, Community and the owner notice composer.
- Photo posts + pinned notices (2026-06): composer has camera capture (`capture="environment"`) and gallery
  buttons with inline preview/remove and an uploading state; `order_feed()` pins each gym's newest owner
  announcement to the top of `/api/me/feed` and `/api/gyms/{id}/posts`, shown as a PINNED NOTICE card.
- Automatic daily reminders (2026-06): `.emergent/crons.yml` cron `daily-reminders` (08:30 IST) calls
  `POST /api/cron/reminders` (Bearer `WEBHOOK_CRON_SECRET`, acks immediately and runs work in background).
  It emails + in-app notifies members whose fee is due/overdue or whose membership expires within the
  gym's configurable `reminder_days`, and sends the gym owner a daily summary. `reminder_log` collection
  keys on membership+kind+date so a member is never reminded twice in one day.

- ADMIN nav: Dashboard, Feed (owner view of the member feed + notice composer), Requests, Members,
  Payments, Issues, Reports, Gym Profile, Logout.
- WhatsApp + location (2026-06): `whatsapp.py` sends every in-app notification to the member's WhatsApp via
  Twilio when `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_WHATSAPP_FROM` are set (safe no-op when
  blank); `GET /api/integrations/status` drives a status card in admin Gym Profile with a `POST
  /api/admin/whatsapp/test` self-test button. Twilio creds supplied by the user are a TRIAL account with no
  registered WhatsApp sender, so the sender is the sandbox `whatsapp:+14155238886` and delivery only works
  after the recipient sends the sandbox join code (or after upgrading + approving a template via
  `TWILIO_CONTENT_SID`). Send failures are contained and logged, never breaking notifications. `GET /api/gyms` accepts
  `lat`/`lng`/`radius`, returns `distance_km` (haversine) and sorts nearest-first; Home has a "Near me"
  button, radius selector and per-card distance, and city search also matches address.
- Gym removal (2026-06): `DELETE /api/admin/gyms/{gym_id}?confirm_name=` (owner-only, exact-name confirm)
  notifies members the gym closed, then cascade-deletes memberships, requests, payments, posts, comments and
  recently-viewed rows; surfaced as a "Danger zone" card at the bottom of admin Gym Profile.
- Pause & export (2026-06): `PUT /api/admin/gyms/{id}/visibility` hides a gym from discovery and blocks new
  join requests while keeping all member/payment/community data (members are notified); profile saves never
  change visibility. `GET /api/admin/gyms/{id}/export?kind=members|payments` streams CSV, offered from the
  new "Visibility & data" card and inside the delete confirmation dialog.
- Registration robustness (2026-06): global `RequestValidationError` handler returns one readable sentence;
  `register()` normalises phone (strips formatting, requires 10 digits), lowercases/trims email, and returns
  explicit duplicate-email / duplicate-phone / already-registered-with-Google messages; phone login also
  normalises formatting. Register form validates inline with per-field errors.
- WhatsApp diagnostics (2026-06): every send attempt is logged to `whatsapp_log`;
  `GET /api/admin/whatsapp/diagnostics` (admin) returns enabled/sender/sandbox plus the last 10 attempts with
  masked phones and human-readable failure reasons, surfaced in the admin Gym Profile WhatsApp card together
  with the sandbox join instructions. Twilio trial + sandbox cannot deliver to numbers that have not sent the
  join code — notifications still succeed in-app and by email regardless.
- SMS channel (2026-06): `sms.py` (`sms_enabled()`, `send_sms()`) sends every notification as a text message
  when `TWILIO_SMS_FROM` holds an SMS-capable Twilio number; `core.send_channel_notifications()` fans out to
  WhatsApp + SMS and logs each attempt with a `channel` field; `POST /api/admin/sms/test` and an SMS card in
  admin Gym Profile mirror the WhatsApp controls. Currently OFF (the Twilio trial account owns no number).
## Backlog
- P0: none open.
- P1: online payments (Stripe/Razorpay), member-facing gym reviews.
- P2: QR gym entry + attendance, workout/diet plans, trainer & staff accounts, WhatsApp/SMS/push,
  notification response-shape alignment, DialogDescription a11y polish.

## Next tasks
1. Scheduled daily reminder job for expiring memberships and overdue fees.
2. Online payment gateway integration on top of the existing payments model.
3. Attendance / QR check-in module.
