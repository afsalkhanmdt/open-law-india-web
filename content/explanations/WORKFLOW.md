# Daily content enrichment

Target: up to 10 existing impression-receiving pages per day, no new infrastructure.
Suggested schedule: 10:00 Asia/Kolkata. A connected agent must be scheduled separately.

## Selection
Query Search Console sc-domain:openlawindia.org for the last 28 days (web, page dimension), and query page/query pairs for shortlisted URLs. Prefer finalized data; label partial data. Normalize HTTP to HTTPS, retain court id parameters, strip tracking parameters. Deduplicate document IDs and exclude already enriched records unless their source changes or a correction is needed. Prioritize impressions with positions 1–20 and low CTR; reserve some slots for clicked pages with weak content. Small samples are directional only.

## Source and quality
Read the original archive document in full before writing; if too large, review relevant sections and disposition with enough context or hold. Verify current legal status against authoritative sources where possible; otherwise clearly state the limitation. Never infer guilt from allegations, acquittal from bail, or merits from procedural disposal. Do not add unnecessary personal details. Cite paragraph/page evidence and pin source revisions. Keep original documents intact. Do not publish unsupported interpretations or generic filler.

## Storage and publishing
Use constitution.json and judgments.json in this directory; preserve existing records and schemas. For other document types, first implement and test their renderer. Validate required fields, source links, revision hashes and document identity. Read current blob SHA before updates; avoid overwriting concurrent changes. Batch up to ten validated records, commit, inspect deployment, verify live output when possible. On failure report exact blocker and do not claim publication. Do not expand archive discovery as part of this workflow.

## Measurement
Record baseline date range, impressions, clicks, CTR, average position and publication date for each batch. Compare equivalent 14- and 28-day periods after publication, accounting for crawl lag, low sample sizes and position changes. Report completed, held, failed and verified counts. Alert on exceptions. No new paid API or service without approval.
