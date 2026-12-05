# VLEmoji how-to (R165, owner vibeloop7)

`<VLEmoji>` is the emoji-first component for the app. It is a thin layer over R166 VibeMarks (vibeloop6), and there is one library:
- The rows are in `mobile/src/lib/vibemarks.json` (mirror of `backend/app/data/vibemarks.json`). They are `{id: "VL_<CAT>_<NAME>", category, name, icon|null, moji?, motion?}`.
- The live art comes from `GET /vibemarks`, only while `features.vibeMarks` is ON. It has the variants `light`, `dark`, `active` and `disabled`. Light doubles as inactive.
- Drawn emoji: a row with `moji` is drawn by the existing VibeMoji renderer, with no art copied. The Vault's hidden list (`vibemojiHidden`) and the `vibemojiPictures` override are respected.
- vibeloop6 owns the rows, the admin page (Design Studio, Vibe Marks) and `resolveMark`. Ask vibeloop6 for new rows. Do not edit those files yourself.

## Fallback rule
VLEmoji tries the uploaded art first. If there is none, it uses the VibeMoji (`moji`), unless that emoji is hidden, or else the built-in `<Icon>` (`icon`). If neither is there, it shows the row's name as text.
It never shows a system emoji and never a third-party icon. With `features.vibeMarks` OFF, no uploaded art is shown.
Only vibeloop6's resolver (`resolveMark` in `mobile/src/lib/vibemarks.ts`) decides what is drawn when the switch is OFF. Today it still returns the VibeMoji when a row has `moji`, even with the switch OFF. vibeloop6 may change this so that OFF draws only the icon or text. Do not rely on either behaviour in your screen, and do not copy the rule into your own code.
Where today's look is a raw emoji, keep the old branch behind `cfg.features.vibeMarks === true`, as in the Channels proof. OFF must look exactly as it does today.

## Swap an `<Icon>`
```tsx
import { VLEmoji } from '../components/VLEmoji';
// before: <Icon name="heart" size={20} />
<VLEmoji id="VL_REACT_HEART" size={20} label={$t("app.area.like", "Like")} />
```

## Swap a raw emoji
1. Find its row id. The list is in `.worktrees/.coord/VL7_MOJI_ROWS.json`: `VL_REACT_*` for reactions and `VL_EMOJI_<UNICODE_NAME>` for the rest. Each row's `places` shows where that emoji is used today.
2. Render `<VLEmoji id="VL_..." label={$t("app.<area>.<key>", "...")} />`.
3. Once the raw emoji is gone, lower that file's number in `mobile/test/noEmojiBaseline.json`.

## Props
`id` (required). `label` is the accessibility label; it defaults to the row name, and should be passed translated. `size` defaults to 22. `state` is `active` (default), `inactive` or `disabled`. `color` is used for the icon and text fallbacks.
`onPress` makes it a button with a 44 pt touch target, `selected` while active. While `state` is `active` it gets a tinted round background with an edge, so the state shows even when no art is uploaded. `tint` and `edge` default to the theme tokens `C.violetSoft` and `C.violet`. Disabled is drawn at half opacity.
If the row has `motion` (a motionCatalogue key), the drawing is wrapped in `<Mo motionKey>`. Reduce Motion and the admin motion switches are respected.

## Ids in use
| id | where |
|---|---|
| VL_REACT_HEART, VL_REACT_FIRE, VL_REACT_LAUGH, VL_REACT_WOW, VL_REACT_SAD, VL_REACT_CLAP | chat/screens/Channels.tsx reactions (the proof) |

The "where used" list for the admin comes from vibeloop6's VibeMarks tooling.
