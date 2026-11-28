# Our apps — setup guide (admin)

Shows other apps (Dendo, NXA Ride, any future product) in an "Our apps" section on Glow Home, and holds VibeLoop's own
latest/minimum version + store links for the in-app update note. Admin → **Our Apps** (needs `marketing.read`; edits need
`marketing.write`). Screenshots were taken on a local demo database with placeholder store ids (`…example`).

1. **Add or edit an app** — *Add an app* (or *Edit*): name, tagline, icon (https or uploaded), order, and a link per platform.
   Paste the Google Play link for Android, the App Store link for iPhone, any https link for web. Each link has its own
   *On* box; the *Detected* column shows Google Play / App Store / Web link. On a phone the card opens its own store; if
   that link is off or empty it falls back to the web link; with nothing to open, the card is not shown.
   ![edit](2-admin-edit-app.png)
2. **Where it shows** — *Everywhere*, or *Only in chosen states / cities* (state codes or names, city names). People outside
   those places don't see the card. A person's region is their profile state/city; device location is never used.
3. **Reason + Send for approval** — nothing changes for users yet.
4. **Approve** — a second staff member approves under *Waiting for approval* (the owner may approve alone). Only then does
   it go live. Every proposal and decision is in *Recent decisions* and the Paper Trail.
   ![list](1-admin-our-apps.png)
5. **Hide everything** — the switch on *Section on Glow Home* hides the whole section (also through approval).
6. **VibeLoop update info** — *Edit* on the VibeLoop row: Play Store / App Store links, latest and minimum version per
   platform, and the message. Apps older than *latest* get a dismissible update note; older than *minimum*, a required one.
   ![update](3-admin-vibeloop-update.png)

What users see on Glow Home (web build shown; on Android/iPhone the button reads "Get it on Google Play" /
"Download on the App Store"):

![app](5-app-our-apps-section.png)

API: `GET /apps/family?platform=android|ios|web`, `POST /apps/family/{id}/open`, `GET /apps/update?platform=&version=`.
