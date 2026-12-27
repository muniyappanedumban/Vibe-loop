# My 3D person: where the page and the people come from

`index.html` and `app.js` are the page "LoopVib 3D people" the owner gave on 27 Dec 2026, unchanged except that the list of people in `app.js` grew from 12 to our 36. `people/*.glb` are the 36 bodies of the owner's package "overall done engine/avatar-studio/people" (the light files), invented people from 18 to 28, made with the MakeHuman base data and our own code; no photo of anybody was used, nobody is meant to be recognised. `a/*.webp` are their portraits, drawn by this very page (tools/people3d/me3d_portraits.mjs on the look copy).

| What was used | From | Licence |
|---|---|---|
| Base mesh, shape files, skeleton and weights, face shapes of the 36 people | MakeHuman data (CC0 1.0), as for `../live/p/CREDITS.md` | CC0 1.0, commercial use allowed, no credit asked |
| three.js r188 and its GLTF loader, inside `app.js` | threejs.org, Copyright 2010-2026 Three.js Authors | MIT, the notice stays in the file |
| meshoptimizer decoder (the worker `app.js` makes), inside `app.js` | github.com/zeux/meshoptimizer | MIT, the notice stays in the file |
| Geist font, inside `index.html` | Vercel, github.com/vercel/geist-font | SIL OFL 1.1 |

The hair, clothes, colours, moves, mouth shapes and festival scenes are our own work, written as code. A test (backend/tests/test_me3d_page.py) checks that every person on the page has a body and a portrait.
