# Duplicate screens and APIs (generated)

`backend/.venv/bin/python scripts/find_duplicates.py` — EM-23-005 / EM-23-006.

- Route-methods scanned: 1335
- **Hard API duplicates** (same method + path twice): 0
- Soft API near-duplicates (slash/case/param name): 1
- **Hard screen duplicates** (same component name in two files): 0
- Navigator route names registered twice: 0
- Tables that look duplicated (EM-23-007): 0
- Identical function bodies in different modules (EM-23-008): 1

## Soft API near-duplicates

- `GET` /_site · /_site/

## Identical function bodies (candidates for one shared helper)

- backend/app/routes_advertisers.py:month_range = backend/app/routes_books.py:month_range

