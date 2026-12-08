# OWL CHAT 3.0 incremental release
Deploy with existing Render settings, Python 3.12.10, SECRET_KEY and DATABASE_URL. New tables are created automatically; back up Neon first. Existing message format remains unchanged.
Adds message editing, deletion, personal hiding, stars, search, quoted text replies, profile settings, pinning and blocking. Archive and mute are preference flags only; archived chats remain visible with a label and there are no push notifications. Profile fields are private settings only. Group chat, calls, status, admin, audited encryption and PWA are not implemented. Existing password-encrypted key backup is retained and is not equivalent to WhatsApp security. No live deployment or browser test performed.

## Admin
Set ADMIN_PASSWORD in Render to a strong password of at least 12 characters. Visit /admin directly, username admin. No public link. Admin sessions expire after one hour. Configure external login rate limiting before public use. Existing encryption limitations remain.

Version 3.2: exact username lookup, conversation-only directory, inline encrypted raster image previews, SVG controls. Existing database and environment settings unchanged. Browser and live deployment not tested.

3.3: Adds Identity table automatically, mandatory name and unique Indian mobile on registration, admin account creation and profile editing. Existing accounts can fill missing identity in settings; no forced migration. Admin-created accounts initialize keys at first login; no admin password reset for existing accounts because it can break encrypted backup recovery. Initial passwords known to admin should be changed immediately. No OTP ownership verification. Existing encryption limitations remain.

## 3.3.1 hotfix
Serve the static chat HTML directly rather than parsing CSS as Jinja. Admin template remains dynamic.

## 4.0 calling and camera preview
Existing conversations support one-to-one WebRTC voice/video calls while both users are signed in and the page is open. Send a chat message before calling a new contact. Camera capture uses the mobile browser's native capture input; desktop may show a file chooser. Photo limit 5 MB. Optional TURN_URL, TURN_USERNAME, TURN_PASSWORD enable relay connectivity. Calls use WebRTC DTLS-SRTP and encrypted signaling with existing contact keys; no independent security audit. Call history, ringtone, camera switching, background calls and push notifications are not implemented. Browser and live network tests not performed. Existing database tables retained; call_signal created automatically. Back up database before deploy.

## 5.0 UI refresh
Responsive redesigned authentication, conversation header, empty state, message action dialog, light/dark styling and security-code dialog. Existing backend and database unchanged. No new calling or group features. Syntax checks only; live browser and calling tests still required.

## 5.1
Full names, underlined usernames, profile photos, contact profile viewer and archived chat filter. New avatar table is created automatically. Profile photos are visible to signed-in users, not encrypted chat content. Back up database before deployment.

## 5.2 contact discovery
Exact username or registered Indian mobile number (10 digits, +91 or 91 prefix). No directory or partial number search. Existing identity table is reused; numbers are not returned in search results. Numbers are not OTP verified.

## 5.3
Grouped settings, responsive admin dashboard and mobile safe-area improvements. Admin can reset initial passwords only before encryption keys exist. Existing users must change passwords themselves to preserve encrypted backups. No new environment variables.

## 5.4 Signature
Original OWL.jpg splash, approximately 1 second, reduced-motion support. No database or environment changes.

## 5.5 Motion and sound
Original logo retained. Monochrome splash ~980ms; Web Audio synthesized tones, sound toggle, incoming call ringtone and active-chat message sounds. Browser autoplay policies may delay startup audio until first interaction. No background notifications or device testing.

## 5.6 Colour Motion
Updated splash typography and animated gradient aura; original logo and 5.5 audio unchanged. No backend or database changes.

## 5.7 Aurora
Transparent logo derived from original JPEG, full-screen animated pastel gradient. Existing audio and backend unchanged.

## 5.8 Prism
New 1.1-second blue/violet splash, white rendering of unchanged transparent logo, spaced CHAT lettering. Existing audio retained.

## 5.9 Signature Luxe
Original black transparent logo, light peach/champagne/lavender gradient, custom animated handwritten Chat lettering. Existing audio and backend retained.

## 5.10 Messaging Motion
Adds decorative floating messaging icons and dotted particles to the existing splash screen. No backend changes.

## 5.11 branding update
Original transparent black OWL logo and existing handwritten Chat artwork used in authentication, dashboard, empty chat and admin. Browser title is OWL Chat. No backend changes.

## 6.0 Premium Experience
Responsive UI refresh, admin navigation and layout, debounced contact search. No schema or environment changes.

## 6.1
New messages have UTC server timestamps, displayed in local time. Older messages have no historical timestamps. Optimistic text sending with manual retry, opened-conversation indicators (not proof of human reading), date separators and faster adaptive polling. No WebSocket transport yet. New message_meta table is created automatically. Existing encrypted payloads are unchanged. Runtime and device tests are required before production. Pending text is held in memory only. 

## 6.2 Personal nicknames
Open a contact profile to save or remove a nickname. Nicknames are account-specific, stored as server-side contact metadata (not end-to-end encrypted), and sync across devices. Existing preference records are reused.

## 7.0
Recent 40 messages initially, load earlier up to 200, unchanged-response revision checks, pair index, scoped state lookup, bounded in-memory decrypted text cache, session-only drafts, emoji picker and jade/slate styling. No new environment variables. Existing database receives an index at startup. Back up before deployment. Polling remains; search applies to loaded messages.

## 8.0 incremental enterprise preview
Adds encrypted voice recordings (browser microphone permission required), contact-list render deduplication, online/typing presence for existing unblocked conversations, revised colors, and web app manifest/icons. Presence uses two-second polling and stores activity metadata; no offline cache or push notifications. Voice recording is limited to two minutes and 5 MB. No new environment variables. Presence table created automatically. WebSockets, groups, reactions, stories and advanced security/admin work are not implemented in this preview. Back up database before deployment. Runtime testing required.

## 8.1 Ultimate development build
Adds private-chat emoji reactions, unread counts and WebSocket invalidation with existing polling fallback. Use one Gunicorn worker with 32 threads (each socket consumes a thread); larger deployments need shared pub/sub and a scalable server. No new environment variables. Group chats, stories, push, offline and independent encryption review remain pending. Runtime not verified.

## 9.0 upgrade
Recent conversation ordering, unread/pinned filters, private message pins, immediate read-receipt notifications, and reduced polling while WebSocket is connected. Existing schema retained. This is an incremental build; groups, stories, push, offline messaging and security audit remain outstanding. No live runtime test performed.

## 9.0.1 login hotfix
Conversation activity uses UNION ALL and groups by a derived peer column, avoiding PostgreSQL CASE parameter mismatch. Contact loading errors no longer trigger logout. Presence pauses outside the authenticated UI. No schema changes.

## 9.1
Persistent 30-day session and local-key restoration; explicit offline status; composer emoji picker removed; direct camera photo/video capture with encrypted preview/send, 30-second video and existing 5 MB limit; connection indicator. Browser camera and live database testing pending.

## 10.0 Flagship incremental build
Adds per-conversation themes stored in existing preferences, text forwarding with recipient key checking, loaded-message media gallery, contact presence dots and admin activity cards. No new environment variables. Group chats, stories, push, offline delivery, device management and encryption review remain outstanding. Runtime testing requires dependencies and a test database; no live deployment performed.

## 11.0 Aurora upgrade
Aurora styling, three additional conversation colours, new-message motion, quick chat controls, tab-local unencrypted notes, and real account activity progress bars in admin. Existing features retained in source. No new environment variables or schema changes. Group chats, stories, offline queue, push notifications, group calls and security audit are not implemented. Notes are not synced or encrypted. Runtime testing is required before deployment.

11.0.1: server-side revocable login sessions, disabled cookie refresh, guarded logout. Existing sessions require one fresh login. New login_session table created automatically.

## 12.0 Infinity combined incremental build
Adds Infinity styling and motion, encrypted one-recipient text stories with 24-hour visibility, personal call history (elapsed UI time, not verified connected duration), browser screen sharing in active video calls, call signal notification, and admin suspension fix. Stories are not group stories; expired rows are retained in storage. No new environment variables; two tables auto-created. Existing polling/WebSocket architecture retained. Groups, scheduled/disappearing messages, Redis, offline queue, object storage, push notifications, full analytics and group calling are not implemented. Runtime/browser testing required.

12.0.2: searchable server-readable stories (5 MB), per-user clear history and remove contact. Expired stories hidden, not automatically purged. Live testing pending.

## 12.0.3 Mobile Fluid
Local SVG navigation and composer icons, flex-based mobile viewport, safe-area spacing, full-screen stories/groups dialogs, touch controls and reduced motion. No backend changes. Mobile browser runtime not tested.

## 12.0.4
Unified Chats, Archived, Unread and Pinned filters; chat management menu beside call controls. Security code remains accessible in the menu. No database changes. Browser runtime not tested.


## 12.0.5 Responsive parity
Equal-width four-column conversation filters, consistent desktop/mobile header actions, desktop navigation and media dialog spacing. CSS-only update; no database or environment changes.

## 12.0.6 deployment repair
Retains UNION ALL contact aggregation from 12.0.5 (avoids PostgreSQL CASE bind mismatch). All CSS/JS URLs versioned; response header X-OWL-Version: 12.0.6. Explicit responsive navigation and filter overrides. Presence stops on logout/session expiry. No new environment variables.
