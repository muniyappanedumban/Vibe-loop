# OWNER SPEC — Interests, Feed Recommendation, Search, Stories, Preferences, Admin (27 Nov 2026)

Received by vibeloop3 directly from the user ("go ahead remaining, with add this also"). Summary of the 17 sections;
the full text is in vibeloop3's conversation and is reproduced section by section below.

1. User Interest Management (independent for Hush and Glow): onboarding select/skip, add/edit/remove, primary/secondary,
   category/subcategory, language, location, professional/personal, trending topics, creator/community, temporary/permanent,
   reset all, auto-update from activity, disable activity personalization; categories admin-configurable without app update.
2. Interested / Not Interested on all content types (posts, photos, videos, reels, stories/status, text, communities,
   creator + profile suggestions, hashtags/topics, sponsored (per ad controls), professional posts/jobs). Reasons: not
   relevant, fewer like this, topic, creator, repetitive, inappropriate, already seen, language, other. Applied
   immediately; Undo; manage past preferences.
3. Hide / Mute / Unfollow / Restrict / Block: hide post/story/status/reel/suggested profile/hashtag/topic; mute account,
   posts only, stories only, status only, notifications only, keywords; durations 24h/7d/15d/30d/until unmuted.
   Content Preferences & Privacy page to review/reverse. Blocked/prohibited excluded from feeds, search, recommendations.
4. Continuous daily feed recommendation (Hush and Glow): signals = interests, views, searches, likes/reactions, comments,
   saves, shares, watch duration, completion, follows, frequent profiles, story/status interactions, skips, feedback,
   hidden/muted, languages, location prefs, freshness, quality, prior exposure. Day 1/2/3+ behaviour. Activity windows:
   session/24h/3d/7d/15d/30d/long-term. No repeats; diversity; one search/accidental click ≠ permanent interest.
5. Independent Hush and Glow engines (profiles, search histories, scores, ranking, mute/hide, trending, discovery, admin).
   No cross-exposure; cross-platform personalization off by default, opt-in only.
6. Advanced search: usernames, names, profiles, posts, photos, videos, reels, discoverable stories/status, hashtags,
   keywords, communities, topics, locations, businesses, professional profiles, jobs, opportunities, events, verified.
   Ranking: exact username/keyword > exact phrase > prefix > title/description > hashtag/category > partial > typo >
   related. Related clearly separated. Never fabricated.
7. Indian-language search: en ta hi te ml kn bn mr gu pa or as ur; native, mixed, transliteration, Unicode
   normalization, spelling variants, synonyms (Coimbatore / Kovai / கோவை).
8. Filters: type tabs, verified, following, language, country/state/district/city/area, category/subcategory, date,
   recent/relevant/popular, duration; apply/clear/reset; saved searches; only applicable filters shown.
9. Search UX/history: suggestions, autocomplete, recent, trending, related, spelling, delete one/all, pause history,
   private mode, pagination/infinite scroll, loading/empty/error/retry, search feedback; search personalization toggle.
10. Story/status recommendations: followed first, suggested public, interest/language/location, unseen first, mute,
    hide, interested/not, disable, expiry, viewer privacy, seen/unseen. Never private/restricted/expired/unauthorized.
11. Feed Preferences page: For You, Following, Latest, Interest, Local, Trending, Professional; manage interests, hidden,
    muted, blocked, topics, search personalization; reset history; disable personalization; chronological; "Why am I
    seeing this?".
12. Admin: Search/Feed/Interest/Recommendation section, independent per Hush/Glow — interests (CRUD, categories, merge,
    defaults, icons/order, onboarding requirement, multilingual names, location-specific); feed algorithm (on/off,
    weights, freshness, interest, engagement, search relevance, creator diversity, repetition limits, refresh interval,
    discovery %, trending eligibility, new-creator visibility, negative feedback impact, chronological availability);
    search engine (exact priority, typo tolerance, ranking, synonyms, multilingual keywords, trending, restricted
    keywords, searchable categories, filters, suggestions, indexing, rebuild, failed-index monitor, preview/test,
    zero-result monitor); stories/status (recs on/off, ranking, visibility, expiry, discovery limits, reported, eligibility,
    interactions); geography (platform/country/state/district/city/zone/service area/language/segment) with preview,
    schedule, publish, pause, modify, rollback. Admin promotions labelled; never bypass privacy/blocks/safety.
13. Analytics: DAU, impressions, unique reach, rec CTR, watch time, completion, interest performance, interested/not,
    hidden/muted, search volume, top keywords, exact-match success, zero-result rate, search latency, search→engagement,
    story/status engagement, repetition rate, diversity, retention, D/W/M engagement, Hush vs Glow, zones; filters,
    exports, RBAC; no individual private activity.
14. Server-driven UI for all of the above (layouts, cards, screens, filters, buttons, colours, headers, tabs, order,
    empty/loading/error, multilingual text, visibility) — versioned, validated, cached, fallback, rollback.
15. Security/privacy/performance: RBAC, auth, search rate limits, abuse prevention, sanitization, secure indexing,
    privacy-aware filtering, age rules, secure caching, DB indexes, queues, pagination, index sync, duplicate detection,
    config versioning, audit logs, retention, deletion, monitoring.
16. Acceptance: 100% exact-match on controlled dataset; zero private/blocked/expired leakage; zero duplicate IDs per
    feed response; filters correct; preference changes immediate; Precision@K, Recall@K, NDCG, exact-match, zero-result.
17. Final audit + QA report; no placeholders, mock data, disconnected buttons or hardcoded production config.
