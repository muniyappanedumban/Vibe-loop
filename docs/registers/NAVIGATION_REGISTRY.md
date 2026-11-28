# Navigation registry (EM-26-008)

`NAVIGATION_REGISTRY.csv` lists every route in the mobile app. Generate it from the code with `python3 scripts/gen_navigation_registry.py`; don't edit it by hand.

**Routes:**
- **root:** sign-in and the two module shells, Main (Glow) and ChatMain (Hush).
- **tab-glow / tab-hush:** the bottom tabs. Which tabs show comes from the server's nav config (`navItems`).
- **stack:** every stack screen in `App.tsx`. Each is wrapped in `gate(route)`, so Admin → Screen Switches can turn it off by country, zone or slab. The `needs` column shows a further feature switch.
- **addon:** screens registered through `mobile/src/screens/extras`. The `extras` column shows the Glow/Hush Extras entry and its flag.

**Other columns:**
- `callers` / `calls`: the files that navigate to the route by its literal name.
- `orphan?`: no literal caller and no Extras entry. The route may be reached through a computed name (menus, deep links, server nav), so check each one before removing it.

Count on develop at generation time: 263 routes, of which 10 are tabs and 13 are `orphan?`.
