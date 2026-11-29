# Our apps — setup guide (admin)

Shows other apps (Dendo, NXA Ride, any future product) inside VibeLoop and holds VibeLoop's own latest/minimum version and
store links for the update note. Admin → **Our Apps** (`marketing.read`; edits need `marketing.write`). Every change is a
proposal; it goes live only after a second staff member approves (a different person, the owner included; the owner can switch this off for Our Apps only). Screenshots come from a
local demo database with placeholder store ids (`…example`) and demo logos.

## 1. Section & layout (server-driven)
- **Where it appears**: *Section in the Home feed*, *Icon in the top corner (opens a sheet)*, or *Both*.
- **Style**: *Cards* (logo, name, tagline, button) or *Icon grid* (logo + name).
- **Top-corner icon**: a built-in icon, or upload an image (optional) to replace it. Title, subtitle, button text, taglines on/off.
- **The switch** hides everything — section and top-corner icon. Send the change with a reason → approve.

![layout](admin-1-layout-and-apps.png)

## 2. Each app
- Name, tagline, **logo** (upload PNG/JPG/WebP or paste an https link — optional; without one a letter tile is shown), order, *Show this app to users*.
- **Links per platform**: paste the Google Play link (Android), App Store link (iPhone), any https link (web). Each has its own *On* box; *Detected* confirms which store it is.
- **Open the installed app (optional)**: an app link such as `dendo://home` (or an Android `intent://…` link). The phone tries it first — if the app is installed it opens directly; if not, the store link opens.
- **Where it shows**: everywhere, or only chosen states / cities (from the person's profile region; device location is never used).

![edit](admin-2-edit-app-logo-links.png)

## 3. What users see
Cards in the Home feed + top-corner button (left), and the sheet that the top-corner button opens (right):

![home](app-cards-home.png) ![sheet](app-cards-top-sheet.png)

Top corner only, icon-grid style, with an uploaded top-corner image:

![icons](app-icons-top-sheet.png)

(Web build shown, so buttons read "Open link". On Android/iPhone they read "Get it on Google Play" / "Download on the App Store", or your own button text.)

## 4. VibeLoop update info
*Edit* on the VibeLoop row: store links, latest and minimum version per platform, message. Older apps get a dismissible
update note (vibeloop2's UpdateNote reads `/apps/update`); below the minimum it can't be dismissed.

API: `GET /apps/family?platform=android|ios|web`, `POST /apps/family/{id}/open`, `GET /apps/update?platform=&version=`.
