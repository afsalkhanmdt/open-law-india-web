# Court document cache maintenance

**Automatic invalidation is deferred.** When an existing order changes, the person publishing the change must purge that document manually. A GitHub edit alone can leave the old copy available for up to 30 days.

## What is cached

The shared reader at `/laws/courts/order/?id=…` loads text from `/assets/court-source-v1.bin?id=…`. Both paths stay outside the Worker route. On a miss, the reader calls `/laws/courts/order/source?id=…`. The Worker reads the archive and caches valid text for up to 2,592,000 seconds at the serving Cloudflare location. Other locations fill independently. Eviction can happen earlier. The source endpoint returns `private, no-store` but can reuse the cached document internally.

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
