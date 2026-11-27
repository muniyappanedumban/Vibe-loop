# FSI evaluation: search and feed quality

This covers spec §16 and vlq #192.

**How it was measured:** the acceptance test `backend/tests/test_fsi_evaluation.py` builds a small controlled dataset and measures search and feed quality against it. Metrics come from `backend/app/search_eval.py`.

## Dataset (controlled)

| Area | What the test creates | What it checks |
|---|---|---|
| People | 5 accounts with deliberately similar handles: `@meena`, `@meena.kovai`, `@meenakshi`, `@arun.dev`, `@arunima` | For each exact handle searched, the exact account must rank first |
| Hush hoods | 5 hoods: "Kovai Coders", "கோவை சமையல்", "Coimbatore Runners", "Madurai Music", "Chennai Chess" | Queries `kovai`, `கோவை` and `coimbatore` must each find all three Coimbatore hoods through the synonym group. `madurai` and `chennai` must find their hood. |
| Leakage | Posts that must never appear | A blocked author's post, a hidden post, a circle-only post from someone the viewer isn't in a circle with, and a post containing a muted keyword |

## Results (27 Nov 2026, local run on branch task/184-modules)

| Metric | Value | Target |
|---|---|---|
| Exact-match success | 1.0 | 1.0 |
| Precision@3 | 1.0 | — |
| Recall@3 | 1.0 | 1.0 |
| NDCG@3 | 1.0 | ≥ 0.9 |
| Zero-result rate | 0.0 | 0.0 |
| Leaked results in search | none | none |
| Leaked results in the feed | none | none |
| Duplicate ids in one feed response | 0 | 0 |

## Limits

- These numbers hold for this controlled dataset only. They are not a claim about production relevance.
- Real-traffic metrics need search logging: query, latency, zero-result rate and click position. That is the next part of #192, and the numbers will be added here once it exists.
- Indic transliteration works through admin-managed synonym groups. There is no automatic script-to-script transliteration yet, so a place name without a group only matches in the script it was written in.
