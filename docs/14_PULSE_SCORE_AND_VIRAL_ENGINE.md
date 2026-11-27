# 14 · Pulse score and the "viral engine": how Glow ranking really works

This doc describes the ranking code as it is today. In v7, "Pulse score" names the ranking score below.

**Code:**
- `backend/app/ranking.py` (features, weights, diversity);
- `routes_ranking.py` (`GET /feed/v2`, Why this post, admin config);
- `spark_boost.py` (Spark Boost);
- `routes_feed.py` (the older `/feed`, kept for old app builds).

Items marked **Not implemented** are named in v7 but don't exist in the code.

## 1. Which tabs are ranked

| Mode | Ordering |
|---|---|
| `foryou` | Ranked (sections 2–5), with Spark Boost applied |
| `trending` | Ranked inside a 48 h window. Relationship, interaction and category are set to 0, so it is the same for everyone. Spark Boost applied |
| `circle` | Ranked, but only people you follow, your friends, and you. No boosts |
| `fresh`, `mood`, `interests` | Strictly newest first (keyset paging on `at, id`). Never ranked or boosted |

Ranked pages are reproducible. The first page fixes a snapshot time `t0`, which the cursor carries, so nothing repeats or jumps while you scroll.

## 2. Candidates and filters (before any scoring)

1. Posts that are not hidden and not scheduled, newer than `windowDays` (14 days), up to `candidateLimit` (600), newest first.
2. **Removed before scoring:**
   - authors you blocked or who blocked you;
   - posts whose audience doesn't include you (Inner Circle, private profiles you don't follow);
   - your Not-interested choices: the post, the author, or the topic, which covers both interest and mood.
3. **Safety hold:** posts with open reports at or above `safetyReportThreshold` (3) are dropped, except your own.

Nothing later in the pipeline can add back a post removed here. That includes boosts.

## 3. Features (each 0–1, except relationship, which is 0–1.5)

| Feature | Formula (`ranking.features`) |
|---|---|
| `recency` | `0.5 ^ (age_hours / halfLifeHours)`, with half-life 18 h by default (exponential decay) |
| `relationship` | 1.5 for a close friend, 1.0 for a friend or someone you follow, otherwise 0 |
| `interaction` | `min(1, your reactions + 2×comments on this author in the last 30 days / 6)` |
| `engagement` | Quality, not raw taps: `q = reactions + 3×comments + 4×saves + 4×shares`, then `min(1, ln(1+q) / ln(1 + max(10, views/4 + 10)))`. It is normalised by views, so big accounts don't win just by being big |
| `completion` | Share of views watched to the end (Pulse Signals `post_views`). **Fallback:** 0 when there is no watch data, so text posts aren't penalised beyond losing this term |
| `category` | 1.0 if the topic is one of your chosen interests, otherwise `min(1, posts you liked in this topic / 5)` |

## 4. Score (`ranking.score`), the "Pulse score"

```
weights (defaults): recency 1.0 · relationship 0.8 · interaction 0.6 · engagement 0.7 · completion 0.5 · category 0.4
Feed Dial:          relationship weight × (2 × friendsDial)     friendsDial 0 = discovery … 1 = people you know (default 0.5)
                    engagement weight   × (0.5 + hypeDial)      hypeDial    0 = calm … 1 = hype            (default 0.5)
score = Σ weight_k × feature_k
```

- Admins change the weights (0–5) and limits through `PUT /admin/ranking/config`. Every change is versioned, the last 20 are kept, and `rollback` restores an earlier one. `rankVersion` in each response says which config ranked the page.
- **Spark Boost** (For You and Trending only):
  - The score is multiplied by `min(boost multiplier, maxMultiplier)`. The default cap is 1.5×.
  - It applies only to public posts that already passed section 2.
  - It is skipped when the viewer turned boosts off, or set the dial to "people you know" and doesn't know the author.
  - At most `maxPerPage` (2) boosted items count per page. Each one is labelled "Boosted".

## 5. Diversity re-rank (`ranking.diversify`)

A greedy pass over the sorted list:
- at most `maxPerAuthorPerPage` (2) posts per author per page;
- no run longer than `maxSameCategoryRun` (3) of one topic.

If nothing satisfies the caps, the next post is taken anyway, so content is never dropped.

## 6. "Why this post?" (`GET /posts/{id}/why`)

It is built from the same features and the same Feed-Dial-adjusted weights as the score:
- Up to 4 reasons, strongest contribution first, in plain language, e.g. "You follow this person", "You picked Cricket as an interest", "It's fresh — posted 2h ago".
- A Feed Dial sentence, and a boost disclosure when one applies, with the cap explained.
- **It never exposes** report counts, safety or integrity signals, raw weights, or other people's identities.
- Controls: Not interested (post, person, topic), Feed Dial, turn off boosted posts.

## 7. "Viral engine": what exists and what doesn't

- **What exists:**
  - Trending is the same score with the personal terms removed, inside a 48 h window: recency plus engagement quality plus completion.
  - That is the only "viral" mechanism.
  - Shares feed `engagement` (×4).
- **Not implemented:**
  - velocity or acceleration scoring (rate of engagement over time);
  - cascade or reshare-tree propagation;
  - creator-tier ("slab") boosts in ranking;
  - per-region trending;
  - exploration or bandit slots for new creators;
  - a separate "Pulse score" stored per post. The score is computed per request and never persisted.
- **Legacy `/feed`** (old builds): a Hacker-News-style score, engagement with time decay plus a boost for people you follow or are friends with. It honours the Feed Dial when that feature is on. New clients use `/feed/v2`.

## 8. Defaults and limits

| Key | Default | Range |
|---|---|---|
| `halfLifeHours` | 18 | 1–720 |
| `windowDays` | 14 | 1–90 |
| `candidateLimit` | 600 | 50–3000 |
| `maxPerAuthorPerPage` | 2 | 1–20 |
| `maxSameCategoryRun` | 3 | 1–20 |
| `safetyReportThreshold` | 3 | 1–100 |
| `trendingWindowHours` | 48 | 1–720 |
| `pageSize` | 20 | 5–50 |
| Spark Boost `maxMultiplier` / `maxPerPage` | 1.5 / 2 | 1–3 / 0–5 |
