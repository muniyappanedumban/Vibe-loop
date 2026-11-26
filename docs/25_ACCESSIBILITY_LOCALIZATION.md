# 25 · Accessibility and localization

Status as of 26 Nov 2026, develop @ cd99712. Measured from the code (counts come from `grep` over `mobile/src` and
`admin/src`). This file hasn't been checked on a device with a screen reader. Status words: IMPLEMENTED_NOT_VERIFIED / PARTIAL / MISSING / UNKNOWN.
Owner of the accessibility pass: vlq #96 (vibeloop2, after the navigation remodel #85).

## 1. Localization

### How it works (code)

- **Server-driven strings.** `GET /app-config?lang=xx` returns `languages {default, available, strings}`. The app translates with `t(key, englishFallback)` / `useT()` (`mobile/src/lib/config.ts`), and any missing key falls back to the English text in the code.
- **Layers.** Config is merged base → country → zone → slab → `lang:xx` (`config_resolver.py`), so a language pack is just a `lang:xx` layer.
- **Admin.** Admin → Languages (`GET/PUT /admin/languages`) sets the available languages and default, and edits each language's strings with search. Saves are versioned and audited like every config layer.
- **User.** In the app, Region & Lingo picks the app language and country. A zone banner can suggest a language: the seeded `zone:IN-SOUTH` banner suggests Tamil.

### Coverage today

| Language | Offered | Translated strings (seed) | Status |
|---|---|---|---|
| English (en) | yes, default | source text | — |
| Hindi (hi) | yes | 51 keys (navigation, module and feature names, common labels) | PARTIAL |
| Tamil (ta) | yes | 51 keys | PARTIAL |
| Telugu (te) | yes | 51 keys | PARTIAL |
| Kannada (kn), Malayalam (ml), Marathi (mr), Bengali (bn) | yes | **0**: everything falls back to English | MISSING |

- Only **9 mobile source files** call `t()`/`useT()`. Most screen text (about 80 `.tsx` files) is hard-coded English, so choosing Tamil today changes the tab bar and module names, not whole screens.
- The admin console is English only (MISSING; acceptable for staff).
- Server-generated text (notices, push titles, errors, Speak Up replies, emails) is English only (MISSING).
- Dates and numbers: mostly `toLocaleString()` / `toLocaleDateString()` with the device locale; 3 places force `en-IN`. Currency shows ₹ via the money helpers. UNKNOWN: Indian digit grouping (lakh/crore) on every money screen.
- Scripts: no custom fonts are bundled (`mobile/assets` has icons only), so Indic text uses the system fonts. UNKNOWN: rendering quality on low-end Android.
- RTL: no RTL languages are offered, and there's no RTL handling in code. Urdu would need it.

### To reach "translated" for each language

1. Move hard-coded screen text to `t()` keys, screen by screen (vibeloop2 remodel).
2. Translate the key set per language in Admin → Languages, then have a native speaker review it.
3. Localize server notices and push text: add `lang` to the notice templates.
4. Check font rendering for all 8 scripts on a low-end Android device.

## 2. Accessibility

| Area | Evidence in code | Status |
|---|---|---|
| Screen-reader labels (mobile) | 170 `accessibilityLabel` and 100 `accessibilityRole` uses, against about 243 raw touchable elements (custom button components not counted) | PARTIAL: coverage not measured per screen |
| Screen-reader labels (admin) | 97 `aria-label` against 172 `<button>` elements. Many buttons have visible text, which is fine | PARTIAL |
| Dynamic type / system font scaling | No `allowFontScaling` / `maxFontSizeMultiplier` handling found; layouts are untested at large font sizes | UNKNOWN |
| In-app text size | Hush has its own text size setting (`FONT_SCALE` s 0.88 / m 1 / l 1.15 / xl 1.3) applied in chats | IMPLEMENTED_NOT_VERIFIED (Hush chat only) |
| Reduce Motion | No `AccessibilityInfo` / reduce-motion checks found. The motion task (vlq #103) requires them | MISSING |
| Colour contrast | Not measured. The design tokens are in `docs/DESIGN_SYSTEM.md` and the app themes | UNKNOWN (vlq #96: ≥ 4.5:1) |
| Touch target size | Not measured | UNKNOWN |
| Captions for video / audio | No auto-captions (vlq #98). Users can't add caption tracks | MISSING |
| Voice notes | Playback speed 1× / 1.5× / 2× | IMPLEMENTED_NOT_VERIFIED |
| Alt text for images | No alt-text field on posts or media | MISSING |
| Keyboard navigation (admin web) | Standard HTML controls. Not audited | UNKNOWN |

## 3. Acceptance checklist for vlq #96

- Every touchable has a role and a label; images have a label or are marked decorative.
- TalkBack (Android) walk-through of sign-in, Hub, Make, Hush chat, Speak Up and settings, with no unlabeled controls.
- 200 % system font: no clipped or overlapping text on those screens.
- Reduce Motion respected (vlq #103).
- Contrast at least 4.5:1 for body text in both the Glow and Hush themes.
- Alt-text field on photo posts, read by the screen reader.
