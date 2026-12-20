# Community service

Use a separate Workers Free project. Bind D1 as DB after applying schema.sql and Workers AI as AI. The database generates a rate limit salt. Keep it private. Opening /health runs a one-time synthetic classifier check without saving a post. Run node community/test.mjs with Node 24 to test the API with SQLite and simulated classifications. Test the real classifier with synthetic examples on a dedicated preview database before enabling writes.

Set the verified HTTPS Worker origin in scripts/community.js. In D1 run UPDATE readiness SET state='on' WHERE id=1 AND state='passed' to accept entries after the checks. Set state to paused to halt writes or pending to retest. The production origin is https://openlawindia.org. No account or client token is needed. Limit entries to four per IP per hour and 25 globally per hour. Treat origins as a browser restriction, not authentication. No IP addresses are written to D1. The hourly bucket is derived using a secret and expires after two hours, with cleanup on subsequent writes.

Review exceptions in the private D1 console with SELECT id,topic,body FROM posts WHERE state='held'. Change state to published or hidden by specific id after review. Do not copy private posts to public issue trackers. Model failures return an error and do not publish. Only an exact PUBLISH verdict passes. Automated screening can still make mistakes.

## Reviewing exceptions

Open the private Cloudflare D1 database openlawindia-community in Studio and select the moderation_queue view. It contains held and reported entries. For a held post, review the original contribution and any generated draft in details before setting its state in posts to published or hidden. For a reported post, hide it if necessary and set resolved to 1 in reports. The public summary endpoint exposes aggregate counts and latest IDs only. The Open Law India Watchdog checks these counts daily. Never repost private entries in tickets.

## Public participation

The Worker accepts screened references to selected HTTPS government, parliamentary and research domains. Other URLs and messages containing contact details are held. Model decisions can be wrong. Each accepted new idea gets a generated clause and a discussion page. Replies and amendments remain separate public contributions. The original suggestion and clause stay available as version 1. No contribution acquires official legislative status through this service. RSS readers can subscribe per discussion. Browser follows are device-local.

Apply schema.sql before upgrading the Worker. The database changes are additive. Run node community/test.mjs with Node 24 before deployment.
