# Finding new pages in Google

The website checks for new judgments at 03:17, 09:17, 15:17 and 21:17 IST. This is 90 minutes after each scheduled collection. The 06:43 IST build still runs daily. The 10:13 IST check and the four judgment checks rebuild if the published bills, proposals or judgments revision differs. GitHub can delay scheduled jobs. A push or manual run on main builds unconditionally.

The build reads the previous live indexing-state.json, hashes visible content and links, checks static canonical and robots tags, and publishes sitemap-recent.xml through sitemap.xml. The separate court archive snapshot stays separate. Missing OCR text remains excluded. The first run starts observation of existing public bills, proposals, recent judgment documents and the three landing pages. It does not infer their original publication times from a decision date. Subsequent new and changed URLs remain in the rolling feed for 30 IST calendar days, together with the landing pages. Only a meaningful content change or first publication gives a URL a lastmod. The dynamic directory entries have membership tracking only.

The checkpoint checks the deployed run ID, sitemap membership and actual HTML for new and changed pages. It prints public paths plus first publication, latest content change and first observation dates for the monitor. Failed reads retry before failing the checkpoint. Check the Actions run and the live page before retrying a failed checkpoint. If a different deployment superseded it, inspect that deployment instead. A broken site build keeps the previous production manifest.

## Daily Search Console monitor

Search Console access stays in the authenticated watchdog. Never commit inspection data, tokens or the private ledger. The monitor reads the latest completed production checkpoint log from the GitHub connector. Pass the log and the owner's private JSON ledger to scripts/index_watch.py using the IST date. The planner returns same-site paths only. Run it again with an additional JSON object mapping each checked path to its Search Console indexStatusResult and save the updated ledger privately. No inspection request submits a URL for indexing.

The first scheduled day checks new pages, followed by discovery at day 3, indexing at day 7 and outstanding pages at days 14 and 28. Priority goes to seven-day checks. The queue permits up to 1,600 daily inspections with remaining quota reserved for fixed URLs, retries and other use. Errors remain pending. The alert summary distinguishes blocked, alternate, unknown, crawled and indexed results. An incomplete day-seven cohort has no percentage. The 90% threshold is an operational target. The delay metric measures the first observed indexed result, since Google does not give an exact indexing timestamp.

Run offline tests with Python 3 using the following command.

    python3 -m unittest discover -s tests -p 'test_index*.py'
