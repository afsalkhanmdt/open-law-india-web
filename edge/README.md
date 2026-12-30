# Court order delivery

The public /laws/courts/order/?id=... page is static. Keep it outside Workers Routes. The browser loads /assets/court-source-v1.bin?id=... with browser storage disabled. This URL must also stay outside Workers Routes, with the full query in its CDN key. The Pages origin supplies a tiny placeholder. Only a 200 with an exact X-Court-Id is an order.

On a miss the reader requests /laws/courts/order/source?id=... from the same origin. Route openlawindia.org/laws/courts/order/source* to openlawindia-court-reader. Leave openlawindia.org/reader/* unchanged for directories and laws. Do not enable Workers Cache or cache the source endpoint itself.

The Worker validates the ID, fetches the archive, returns plain text, and writes a separate public response to caches.default at the asset URL for up to 30 days (2,592,000 seconds). This is local to one Cloudflare location. A cold location, eviction or expiry requires a new fill. Errors and removals never populate the CDN. After a correction or deletion, purge only https://openlawindia.org/assets/court-source-v1.bin?id=<id> with the original slash-separated ID. For a move purge the old ID. Leave unchanged orders and the shared reader alone. No browser requests to GitHub are needed for court data. The archive link is for manual navigation.

The frontend parses and renders the record, sets canonical and metadata tags, and checks any reviewed explanation against the source blob. Crawlers need JavaScript for these pages.

Push edge changes to main to deploy the module with GitHub Actions. Verify a cold load and repeat at the same edge. The repeated document request should return CF-Cache-Status HIT with a matching X-Court-Id and no request to the source endpoint. If the CDN is unavailable, the reader can use the source endpoint. An exhausted Worker allowance can prevent cold loads.

For rollback to server rendering, restore a compatible website build, Worker and deployment check before expanding the Worker route. Do not point the old client directly at GitHub.
