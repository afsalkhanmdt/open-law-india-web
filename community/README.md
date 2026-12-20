# Community service

Use a separate Workers Free project. Bind D1 as DB after applying schema.sql and Workers AI as AI. Store a random RATE_SECRET as a Worker secret. Leave POSTING unset until the deployed service passes read-only checks. Run node community/test.mjs with Node 24 to test the API with SQLite and simulated classifications. Test the real classifier with synthetic examples on a dedicated preview database before enabling writes.

Set the verified HTTPS Worker origin in scripts/community.js. Set POSTING to on to accept entries and unset it to pause writes. The production origin is https://openlawindia.org. No account or client token is needed. Limit entries to four per IP per hour and 25 globally per hour. Treat origins as a browser restriction, not authentication. No IP addresses are written to D1. The hourly bucket is derived using a secret and expires after two hours, with cleanup on subsequent writes.

Review exceptions in the private D1 console with SELECT id,topic,body FROM posts WHERE state='held'. Change state to published or hidden by specific id after review. Do not copy private posts to public issue trackers. Model failures return an error and do not publish. Only an exact PUBLISH verdict passes. Automated screening can still make mistakes.
