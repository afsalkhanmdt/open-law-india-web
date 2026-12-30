# Finding new pages in Google

The website checks for new judgments at 03:17, 09:17, 15:17 and 21:17 IST. This is 90 minutes after each scheduled collection. The 06:43 IST build still runs daily. The 10:13 IST check and the four judgment checks rebuild if the published bills, proposals or judgments revision differs. GitHub can delay scheduled jobs. A push or manual run on main builds unconditionally.

The build reads the previous live indexing-state.json, hashes visible content and links, checks static canonical and robots tags, and publishes sitemap-recent.xml through sitemap.xml. The separate court archive snapshot stays separate. Missing OCR text remains excluded. The first run starts observation of existing public bills, proposals, recent judgment documents and the three landing pages. It does not infer their original publication times from a decision date. Subsequent new and changed URLs remain in the rolling feed for 30 IST calendar days, together with the landing pages. Only a meaningful content change or first publication gives a URL a lastmod. The dynamic directory entries have membership tracking only.

The checkpoint checks the deployed run ID, sitemap membership and actual HTML for new and changed pages. It prints public paths plus first publication, latest content change and first observation dates for the monitor. Failed reads retry before failing the checkpoint. Check the Actions run and the live page before retrying a failed checkpoint. If a different deployment superseded it, inspect that deployment instead. A broken site build keeps the previous production manifest.

## Daily Search Console monitor

Search Console access stays in the authenticated watchdog. Never commit inspection data, tokens or the private ledger. The monitor reads the latest completed production checkpoint log from the GitHub connector. Pass the log and the owner's private JSON ledger to scripts/index_watch.py using the IST date. The planner returns same-site paths only. Run it again with an additional JSON object mapping each checked path to its Search Console indexStatusResult and save the updated ledger privately. No inspection request submits a URL for indexing.

The first scheduled day checks new pages, followed by discovery at day 3, indexing at day 7 and outstanding pages at days 14 and 28. Priority goes to seven-day checks. The queue permits up to 1,600 daily inspections with remaining quota reserved for fixed URLs, retries and other use. Errors remain pending. The alert summary distinguishes blocked, alternate, unknown, crawled and indexed results. An incomplete day-seven cohort has no percentage. The 90% threshold is an operational target. The delay metric measures the first observed indexed result, since Google does not give an exact indexing timestamp.

Run offline tests with Python 3 using the following command.

    python3 -m unittest discover -s tests -p 'test_index*.py'

## Search performance and metadata

The Search Console SEO review is performed in the authenticated assistant, not GitHub Actions. No Search Console credentials, individual query strings, rankings or private analytics are committed. The selected public record identifiers in `content/seo/priority-orders.json` are a bounded navigation manifest (maximum 50). Builds verify each selected archive document and link to its existing canonical order URL using case number, court and decision-date path; unavailable records are omitted. No case body or party name is duplicated into the manifest or directory.

The court SEO formatter and existing source-based case-name parser are shared between the Worker and static browser reader from the marked block in `edge/worker.mjs`. The Worker uses the current raw source and existing revision checks; the browser fallback reads that same source. This keeps metadata fresh without adding a Worker route, new fetches at request time, or additional indexable document aliases. Court SEO work must not change the document reader, source redactions, cache TTLs, or tracking privacy. Reviewed explanations continue to require an exact source blob match.

Bill snippet metadata uses the existing lifecycle record; GST abbreviations in title tags do not replace official visible bill headings. Constitution title subjects and related links are restricted to verified archive provisions. Metadata-only changes to this initial priority cohort are tracked in the rolling sitemap without resetting unrelated document history.

The production checkpoint probes permanent HTTP-to-HTTPS redirects for the homepage, Article 32 and the Integrated GST bill. It does not change Cloudflare settings. If a probe fails, verify the zone-level redirect and canonical paths before requesting recrawl. Do not use Google's Indexing API to submit ordinary legal pages.

For ongoing SEO review, compare complete finalized Search Console windows, separately rank page and query opportunities, and cap suggestions by verified potential additional clicks. Use comparable unchanged pages and the same search type/device mix when assessing changes. Never treat provisional data as final or add overlapping page/query estimates. Review after 14 and 28 days; no title changes based on a single day's sparse impressions, private-person queries or guessed case outcomes.

Offline regression command:

    python3 -m unittest discover -s tests -p 'test_index*.py'

## Court sitemap processing groups

The legacy frozen court sitemap index and every compressed child sitemap remain unchanged. The build derives independent High Court indexes named `sitemap-courts-high-courts-part-01.xml` through `part-07.xml` (50 shards per group, 13 in the final current group) from the legacy index, rejecting numbering gaps and missing files. These indexes and the existing Supreme Court shard are advertised directly in robots.txt. They are not nested inside another sitemap index. The deployment checkpoint compares all published groups to the legacy listing and checks robots.txt.

Submit the seven independent index URLs individually in Search Console. Keep the legacy index and existing submissions; compare per-group discovered URL counts and crawl dates. This improves observability, not a guarantee Google will process or index every URL.
