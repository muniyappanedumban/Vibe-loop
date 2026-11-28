# Duplicate screens and APIs (generated)

`backend/.venv/bin/python scripts/find_duplicates.py` — EM-23-005 / EM-23-006.

- Route-methods scanned: 1335
- **Hard API duplicates** (same method + path twice): 0
- Soft API near-duplicates (slash/case/param name): 1
- **Hard screen duplicates** (same component name in two files): 0
- Navigator route names registered twice: 0
- Tables that look duplicated (EM-23-007): 0
- Identical function bodies in different modules (EM-23-008): 1
- UI components with the same name in two files (EM-23-009): 10
- Identical UI component bodies in two files (EM-23-009): 2

## Soft API near-duplicates

- `GET` /_site · /_site/

## Identical function bodies (candidates for one shared helper)

- backend/app/routes_advertisers.py:month_range = backend/app/routes_books.py:month_range

## UI components with the same name in two files

- mobile: `Chips` in mobile/src/chat/screens/HushSettings.tsx, mobile/src/screens/extras/B12.tsx, mobile/src/screens/extras/B13.tsx, mobile/src/screens/extras/B4.tsx
- mobile: `Empty` in mobile/src/screens/Insights.tsx, mobile/src/screens/extras/B10.tsx, mobile/src/screens/extras/B11.tsx, mobile/src/screens/extras/B12.tsx, mobile/src/screens/extras/B13.tsx, mobile/src/screens/extras/B14.tsx, mobile/src/screens/extras/B15.tsx, mobile/src/screens/extras/B16.tsx, mobile/src/screens/extras/B17.tsx, mobile/src/screens/extras/B2.tsx, mobile/src/screens/extras/B3.tsx, mobile/src/screens/extras/B4.tsx, mobile/src/screens/extras/B5.tsx, mobile/src/screens/extras/B6.tsx, mobile/src/screens/extras/B7.tsx, mobile/src/screens/extras/B8.tsx, mobile/src/screens/extras/B9.tsx
- mobile: `Library` in mobile/src/screens/AudioStudio.tsx, mobile/src/screens/Library.tsx
- mobile: `Loading` in mobile/src/chat/screens/HushSettings.tsx, mobile/src/screens/Security.tsx
- mobile: `Off` in mobile/src/chat/screens/Channels.tsx, mobile/src/chat/screens/HushSettings.tsx, mobile/src/screens/Money2.tsx, mobile/src/screens/extras/B7.tsx, mobile/src/screens/extras/B9.tsx
- mobile: `Pill` in mobile/src/screens/Business.tsx, mobile/src/screens/extras/B13.tsx
- mobile: `Row` in mobile/src/chat/screens/Channels.tsx, mobile/src/components/UI.tsx
- mobile: `SignButton` in mobile/src/screens/Money.tsx, mobile/src/screens/Payouts.tsx
- mobile: `Toggle` in mobile/src/components/UI.tsx, mobile/src/screens/extras/B12.tsx
- mobile: `Wait` in mobile/src/screens/Addons.tsx, mobile/src/screens/extras/B10.tsx, mobile/src/screens/extras/B11.tsx, mobile/src/screens/extras/B12.tsx, mobile/src/screens/extras/B13.tsx, mobile/src/screens/extras/B14.tsx, mobile/src/screens/extras/B15.tsx, mobile/src/screens/extras/B16.tsx, mobile/src/screens/extras/B17.tsx, mobile/src/screens/extras/B2.tsx, mobile/src/screens/extras/B3.tsx, mobile/src/screens/extras/B4.tsx, mobile/src/screens/extras/B5.tsx, mobile/src/screens/extras/B6.tsx, mobile/src/screens/extras/B7.tsx, mobile/src/screens/extras/B8.tsx, mobile/src/screens/extras/B9.tsx

## Identical UI component bodies (candidates for one shared component)

- mobile/src/screens/Money.tsx:SignButton = mobile/src/screens/Payouts.tsx:SignButton
- mobile/src/screens/Security.tsx:Loading = mobile/src/screens/extras/B10.tsx:Wait = mobile/src/screens/extras/B11.tsx:Wait = mobile/src/screens/extras/B12.tsx:Wait = mobile/src/screens/extras/B13.tsx:Wait = mobile/src/screens/extras/B14.tsx:Wait = mobile/src/screens/extras/B15.tsx:Wait = mobile/src/screens/extras/B16.tsx:Wait = mobile/src/screens/extras/B17.tsx:Wait = mobile/src/screens/extras/B2.tsx:Wait = mobile/src/screens/extras/B3.tsx:Wait = mobile/src/screens/extras/B4.tsx:Wait = mobile/src/screens/extras/B5.tsx:Wait = mobile/src/screens/extras/B6.tsx:Wait = mobile/src/screens/extras/B7.tsx:Wait = mobile/src/screens/extras/B8.tsx:Wait = mobile/src/screens/extras/B9.tsx:Wait

