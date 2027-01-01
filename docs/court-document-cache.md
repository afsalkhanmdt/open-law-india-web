# Court reader delivery and cache maintenance

The archive reader at `/laws/courts/order/?id=…` serves identical static HTML for every order. A small inline script validates the ID, sets its canonical URL and starts a direct request for the Markdown from the archive on raw.githubusercontent.com. The deferred `/assets/court-reader.js?v=<16 hex digits>` parses the result. All visitors and crawlers get the same code. The ID and text stay out of the shared HTML cache. Never ignore the query string on a route serving per-order content.

## Releasing the reader

- Scope the Cloudflare HTML rule to the exact host `openlawindia.org` and path `/laws/courts/order/`. Share the cache key across queries only while the response is static. Limit any longer edge lifetime to successful responses. Keep the version parameter in the cache key for JavaScript.
- The asset version covers the parser, controls, metadata, links and reviewed IDs. The build checks the compressed HTML size and the browser tests exercise two different IDs with a single reader download.
- After a reader release that needs immediate visibility, wait for Pages deployment and purge only `https://openlawindia.org/laws/courts/order/` in Cloudflare. The URL has no query string. Check the release in a new browser session. Purging the CDN cannot clear an existing browser cache.
- In the publish workflow, compare the build and checkpoint lines starting with `COURT_HTML`. They report the edge location, status, cache age, transfer size and times after connection setup. The two requests reuse a connection when possible. These are spot checks from GitHub runners. Use Search Console and Googlebot-filtered Cloudflare analytics for crawl trends.
- For corrections and removals, update the archive itself and verify the raw response and rendered text. Purging reader HTML will not refresh GitHub’s cache. If an older client could still use the previous document cache, purge the affected document as described below too.

## Previous document cache and rollback

The following procedure applies only to older cached readers or a rollback to the Worker-backed delivery path. The current reader does not call the document cache or source endpoint.

**Automatic invalidation is deferred.** When an existing order changes, the person publishing the change must purge that document manually. A GitHub edit alone can leave the old copy available for up to 30 days.

## What is cached

The previous reader at `/laws/courts/order/?id=…` loads text from `/assets/court-source-v1.bin?id=…`. Both paths stay outside the Worker route. On a miss, the reader calls `/laws/courts/order/source?id=…`. The Worker reads the archive and caches valid text for up to 2,592,000 seconds at the serving Cloudflare location. Other locations fill independently. Eviction can happen earlier. The source endpoint returns `private, no-store` but can reuse the cached document internally.

## When to purge

| Archive change on main | Action |
| --- | --- |
| New ID with no previous copy | None |
| Correction, replacement or redaction | Purge that ID |
| Removal | Purge the removed ID |
| Rename or move | Purge the old ID and any overwritten destination |
| Unchanged document, reader release or unrelated edit | None |

## Manual GitHub Actions shortcut

Once the web repository has Actions secrets `CLOUDFLARE_ZONE_ID` and `CF_PURGE_TOKEN` (Cache Purge for openlawindia.org only), follow steps 1 and 2 below, then use [Purge one court document](https://github.com/afsalkhanmdt/open-law-india-web/actions/workflows/purge-court-document.yml) instead of step 3. Choose **Run workflow**, select **main**, and paste only the slash-separated ID after `?id=` into **key**. Run once per affected ID. The workflow accepts no wildcard or full URL. A successful run means Cloudflare accepted the request. Complete steps 4 and 5 to verify the result. If credentials are missing, use the dashboard procedure.

## Refresh one document

1. Confirm the corrected file or deletion on the main branch of [the archive](https://github.com/afsalkhanmdt/open-law-india). Remove the leading `courts/` and final `.md` from the path to get the ID. Preserve case and literal slashes.
2. For a routine correction, allow the Worker's two-minute upstream URL interval to roll over and check that the archive serves the new content. For urgent removals or redactions, purge immediately, then recheck after this interval and purge the same URL again if stale content returned.
3. In Cloudflare, select **openlawindia.org → Caching → Configuration → Custom Purge → URL**. Submit only the full asset URL below, replacing `<id>` with the actual ID. Keep the query string. Never use Purge Everything for a document change.

   ```text
   https://openlawindia.org/assets/court-source-v1.bin?id=<id>
   ```

4. Open the reader with the same ID and inspect Network requests. For a correction, verify the actual text and matching `X-Court-Id`. A placeholder with status 200 alone proves nothing. A repeat request at the same location should normally return a CDN hit. For a deletion, verify that no old text appears and the source endpoint returns 404.
5. Confirm Cloudflare accepted the purge. A single local test cannot prove every location is fresh. If stale text persists, check the exact URL and upstream content before retrying that URL. Record the ID, revision, time and outcome without copying sensitive text into logs.

## If automation resumes

Run on archive updates. Compare before and after revisions, deduplicate affected IDs, and submit exact URLs only. Stop and alert on incomplete comparisons or failed purges. Test edits, removals, moves and no-op changes with fixtures. Verify the integration with a controlled changed fixture before relying on it. Keep credentials in GitHub Actions secrets and review or revoke unused credentials while automation is paused.

See [reader deployment notes](../edge/README.md) and [Worker implementation](../edge/worker.mjs).
