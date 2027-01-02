# Data & ML Engineering Solutions

Real problems from data pipelines and ML systems (data quality, late and duplicate events, drift, model serving), each with root cause, a working Python fix and tests.

Every problem folder has the same structure:

| File | Contents |
|---|---|
| `README.md` | The incident or requirement, root cause, solution and trade-offs |
| `solution.py` | Working implementation (Python standard library only) |
| `test_solution.py` | Tests that reproduce the problem and prove the fix |

## Problems

<!-- INDEX:START -->
| # | Problem |
|---|---|
| 001 | [Upstream renamed a column and the churn model silently scored garbage for 9 days](problems/001-schema-drift-guard) |
| 002 | [Daily revenue dashboard over-reports by 3% and changes after it is published](problems/002-late-events-dedup-aggregation) |
| 003 | [Fraud model scored near-perfect offline but caught almost nothing after launch](problems/003-point-in-time-feature-join) |
| 004 | [Payment-risk model started declining good customers after an upstream release, and no alert fired](problems/004-feature-drift-psi-monitor) |
| 005 | [Re-running a failed backfill inflated September revenue by 60% on the finance dashboard](problems/005-idempotent-backfill-partition-overwrite) |
| 006 | [Nightly merchant-enrichment job stuck at 199/200 tasks for hours after onboarding one large marketplace](problems/006-skewed-join-key-salting) |
| 007 | [Fraud model's live scores disagreed with offline scores for the exact same transactions](problems/007-training-serving-skew-parity) |
| 008 | [Shipped orders showed as "pending" in the warehouse, and some cancelled orders came back](problems/008-cdc-out-of-order-upserts) |
| 009 | [The morning revenue dashboard showed sales down 59%, and leadership opened an incident over a half-finished file](problems/009-write-audit-publish-partial-load) |
| 010 | [Daily order counts disagreed with the restaurants' totals all summer, and the November hourly chart merged two 1 a.m. hours](problems/010-dst-daily-rollup-timezone) |
| 011 | [Ticket-escalation model scored 84% in validation, then did no better than a coin flip on new customers](problems/011-entity-leakage-random-split) |
| 012 | [Revenue by region jumped 15% overnight with no change in orders, and the sales team started celebrating](problems/012-join-fanout-duplicate-dimension) |
| 013 | [The warehouse quietly disagreed with production: a few orders per day were missing or stuck at an old status, forever](problems/013-incremental-watermark-missed-rows) |
| 014 | [The new chargeback model's merchant feature scored 0.77 AUC in validation, and 0.55 in production](problems/014-target-encoding-leakage) |
| 015 | [The daily revenue report showed 42% of the day's sales, and keyless orders were booked to "Test accounts"](problems/015-null-join-keys-dropped-rows) |
| 016 | [Every dashboard showed a 50% drop in Tuesday's events, but users and revenue were normal](problems/016-partition-volume-anomaly-check) |
| 017 | [Sales table showed a day's revenue twice after the nightly load job was restarted](problems/017-file-reingestion-double-count) |
| 018 | [Fraud alerts went from "84% are real" in testing to 19 out of 20 false alarms in production](problems/018-balanced-sample-threshold-precision) |
| 019 | [Revenue by customer tier was higher than total revenue after a CRM backfill](problems/019-scd2-late-change-overlapping-versions) |
| 020 | [Dashboard queries on the clickstream table got slower every day although data volume was flat](problems/020-small-files-compaction-planner) |
| 021 | [Fraud model recall dropped after every nightly retrain, while offline metrics looked fine](problems/021-label-maturity-training-window) |
| 022 | [Customer dashboard said the average customer was 43 and earned ₹9.6 lakh; the real numbers were 49 and ₹6.8 lakh](problems/022-sentinel-values-skew-aggregates) |
| 023 | [After merging the mobile and partner event feeds, a third of yesterday's events were dated January 1970 and the nightly job crashed on "year 58812"](problems/023-mixed-epoch-units-timestamps) |
| 024 | [Fraud scores for iOS users jumped to the Android level whenever a serving batch had no Android traffic](problems/024-category-encoding-column-order) |
| 025 | [Products with commas or line breaks in their description quietly vanished from the catalogue after every nightly import](problems/025-csv-quoted-newlines-row-loss) |
| 026 | [A fraud model retrained on a "random sample" was great on Asia-Pacific traffic and useless everywhere else](problems/026-head-sample-bias-reservoir-sampling) |
| 027 | [The revenue dashboard showed 35x more money than the bank received after we launched in India](problems/027-mixed-currency-revenue-fx-conversion) |
| 028 | [A "9% conversion lift" from a new checkout page vanished after launch because the 50/50 test was really 52/48](problems/028-ab-test-sample-ratio-mismatch) |
| 029 | [Delivery ETAs were 20 minutes too optimistic all evening while every dashboard stayed green](problems/029-stale-online-features-freshness-ttl) |
| 030 | [Churn model's launch-review accuracy kept coming in about 3 points lower in production](problems/030-test-set-reuse-model-selection) |
| 031 | [The retention team spent a week calling happy customers while the churn model's real high-risk list went uncalled](problems/031-batch-scores-joined-by-row-position) |
| 032 | [After a merchant-onboarding push, customers of 220 honest shops had their cards declined as fraud](problems/032-feature-hashing-merchant-collisions) |
| 033 | [The retention team staffed for 13,400 churners and 6,000 left; most customers flagged "more likely than not to leave" stayed](problems/033-uncalibrated-scores-capacity-forecast) |
| 034 | [The daily wire-total reconciliation alerted every morning over two cents, and each rerun of the job gave a slightly different total](problems/034-order-dependent-float-revenue-totals) |
| 035 | [A tenth of yesterday's revenue was booked to region "Unknown", although every customer had a region in the CRM](problems/035-early-arriving-facts-unknown-region) |
| 036 | [The risk model kept flagging customers who shop once a month, because their "7-day spend" included purchases from months ago](problems/036-row-window-feature-sparse-days) |
| 037 | [Global checkout conversion "jumped" from 3.1% to 4.1% the week a tiny new market launched](problems/037-averaged-daily-rates-weekly-rollup) |
| 038 | [A batch of high-risk applicants scored as "average", and the same customer's risk changed from 39% to 13% between files](problems/038-inference-batch-statistics-scaling) |
| 039 | [Revenue attributed to account managers fell by a third after billing changed its export, while the bank received the same money](problems/039-unicode-join-key-normalisation) |
| 040 | [Yesterday's payments table was missing almost a third of transactions, and the ingestion job said "success"](problems/040-silent-parse-skips-reject-quarantine) |
| 041 | [After a 30-day backfill, the "weekly active users" chart was a flat line at 2,346 for all of October](problems/041-backfill-wall-clock-run-date) |
| 042 | [The fraud review queue went from 2% to 20% of transactions the morning a retrained model went live](problems/042-model-threshold-version-mismatch) |
| 043 | [The orders warehouse had no data for October 10-31, and the loader reported "nothing new" every night](problems/043-unpadded-date-partitions-skipped) |
| 044 | [Fraud on new devices from foreign IPs spiked every other week, right after each "routine" model retrain](problems/044-retrain-on-approved-only-feedback-loop) |
| 045 | [The daily "active customers" table came out empty after someone added one blocklist row without a user id](problems/045-not-in-filter-with-null-drops-all-rows) |
| 046 | [The "units sold per price point" report listed $0.70 twice, and neither row matched the stock count](problems/046-float-price-bucket-keys-split-groups) |
| 047 | [The courier budget came in 15% short every week, although the cost model's accuracy looked fine](problems/047-log-target-forecast-retransformation-bias) |
| 048 | [The product dashboard showed 26% more sessions than real visits, and sessions that looked 3.6 minutes shorter](problems/048-clock-hour-sessions-split-visits) |
| 049 | [The first week of January showed 14% more orders than any other week, and the last week of December came up short](problems/049-iso-week-with-calendar-year-merges-weeks) |
| 050 | [The demand forecast beat every baseline offline, then missed by noticeably more in production from day one](problems/050-centered-rolling-feature-leaks-future-demand) |
| 051 | [Deleted customers kept showing up as active in the warehouse, and re-running the sync never removed them](problems/051-incremental-sync-misses-hard-deletes) |
| 052 | [Northeast orders vanished from the regional dashboard and one SKU's revenue doubled overnight](problems/052-csv-type-inference-strips-leading-zeros) |
| 053 | [Fraud model passed review with 100% offline recall, then caught only 38% of fraud in production](problems/053-oversampling-before-split-inflates-recall) |
| 054 | [Cancelled subscriptions showed as active in the warehouse, and re-running the load "fixed" different customers each time](problems/054-merge-with-duplicate-source-keys-picks-random-row) |
| 055 | [The new checkout "won" its A/B test by 28%, then conversion dropped after it shipped to everyone](problems/055-ab-test-ramp-up-pooled-results-simpsons-paradox) |
| 056 | [Marketing cut ad spend because "customers stay 6 months", but half of them stay longer than 9](problems/056-customer-lifetime-from-churned-only-ignores-censoring) |
| 057 | [Daily payments revenue was overstated after a producer retry storm, although the dedup step reported "0 duplicates"](problems/057-json-key-order-fingerprint-misses-duplicates) |
| 058 | [After switching to downsampled training data, the ad bidder started paying about 7-9x too much for every impression](problems/058-negative-downsampling-inflates-predicted-ctr) |
| 059 | [A freezer full of stock thawed overnight while its temperature chart showed a flat, perfect -19 °C](problems/059-forward-fill-hides-dead-freezer-sensor) |
| 060 | [A button-colour test "won" with a +2.4 point conversion lift, but sales did not move at all after it shipped to everyone](problems/060-shared-hash-buckets-couple-ab-experiments) |
| 061 | [Q1 revenue came in ₹65,000 short for one region because its last two days of March were reported as April](problems/061-excel-serial-dates-shift-quarter-end-orders) |
| 062 | [Help-centre search returned the "Terms of Service" page as the top answer to almost every question](problems/062-unnormalized-embeddings-one-long-doc-tops-every-search) |
| 063 | [A fraud model that flags nothing passed validation and was promoted, because the validation set contained no fraud](problems/063-random-split-leaves-no-positives-in-validation) |
| 064 | [The nightly fraud-scoring job crashed with KeyError: 'bnpl' the day "buy now, pay later" launched, and the hotfix scored it as Apple Pay](problems/064-unseen-category-at-serving-crashes-batch-scoring) |
| 065 | [The toxicity model got softer after a relabelling project because every annotator disagreement became the senior annotator's "ok"](problems/065-majority-vote-ties-go-to-first-annotator-bias-labels) |
| 066 | [The delivery-pricing report showed 10,064 trips in its distance bands for a day with 10,000 deliveries](problems/066-inclusive-band-edges-double-count-boundary-deliveries) |
| 067 | [The "large sizes need a fit check" rule sent every order, size S included, to manual review](problems/067-ordinal-sizes-encoded-alphabetically) |
| 068 | [Sessions per user jumped 26% after the offline-mode release, and some sessions had negative length](problems/068-sessionizing-in-arrival-order-splits-sessions) |
| 069 | [Fraud model rated first-time buyers as long-standing customers, and "days since last purchase" was sometimes negative](problems/069-lag-features-bleed-across-customers) |
| 070 | ["Sales down 50% vs last year" paged merchandising every Monday, while the business was flat](problems/070-year-over-year-by-calendar-date-compares-different-weekdays) |
| 071 | [Finance saw 37% of order revenue vanish the week the US checkout went live, with no errors anywhere](problems/071-event-ids-reused-across-sources-dedup-drops-real-orders) |
| 072 | [A stuck fridge sensor sent 85 °C readings for hours and the "remove outliers" step kept every one of them](problems/072-z-score-outlier-filter-masked-by-the-outliers) |
| 073 | [A retrained fraud model passed the 99% accuracy gate and then flagged no fraud at all for a week](problems/073-accuracy-gate-ships-fraud-model-that-flags-nothing) |
| 074 | [The ticket classifier scored 77% offline but routed most new tickets to the wrong team](problems/074-near-duplicate-tickets-leak-across-train-test-split) |
| 075 | [The churn model's backtest error was 20% lower than anything it achieved in production after a competitor launch](problems/075-walk-forward-split-without-embargo-leaks-label-window) |
| 076 | [The new CTR feature got zero importance in the ad-ranking model, and the top ad slot was no better than random](problems/076-integer-division-ctr-feature-always-zero) |
| 077 | [Fraud model's precision fell for two months while the drift dashboard stayed green every day](problems/077-day-over-day-drift-check-misses-slow-drift) |
| 078 | [After the new mobile SDK shipped, half of the app's page views showed up as "unknown user" in every dashboard](problems/078-json-flattening-key-collision-overwrites-user-id) |
| 079 | [Churn model ignores the "spend bucket" feature after one wholesale account signs up](problems/079-equal-width-bins-one-outlier-puts-everyone-in-one-bucket) |
| 080 | [Customers who added a phone number never got SMS alerts: the nightly diff never saw the change](problems/080-snapshot-diff-misses-changes-to-and-from-null) |
| 081 | [Dashboard said 38% of product viewers bought, but the checkout A/B test planned on it found nothing like that](problems/081-funnel-ignores-step-order-inflates-conversion) |
| 082 | [November revenue report came in 9% short because every Cyber Monday order was missing](problems/082-inclusive-end-date-on-timestamps-drops-last-day) |
| 083 | [The sampled analytics dashboard showed EU traffic at 0% and APAC at double its real share](problems/083-modulo-sampling-on-strided-ids-drops-regions) |
| 084 | [Offline evaluation reported AUC 0.98 for a fraud model that gave almost every transaction the same score](problems/084-tied-scores-sorted-by-label-inflate-auc) |
| 085 | [Order count in the finance report was 3% below the orders table, and the "cancelled by stock-out" tile showed 0%](problems/085-flattening-item-lists-drops-orders-with-no-items) |
| 086 | [The "top campaigns" dashboard was full of campaigns with a handful of clicks, and budget moved to ads that converted no better than average](problems/086-ranking-by-raw-conversion-rate-crowns-tiny-campaigns) |
| 087 | [The fraud model's weekly report said 68% precision while most blocked customers were legitimate](problems/087-stratified-review-sample-unweighted-precision-overstated) |
| 088 | [One in five "winning" A/B tests was a variant identical to control](problems/088-daily-peeking-at-ab-test-declares-false-winners) |
| 089 | [Almost half of our A/A tests showed a "significant" click-through change](problems/089-pageview-level-ab-test-flags-no-effect-changes-as-wins) |
| 090 | [The new churn model predicted almost no churn for consumers](problems/090-dropna-on-optional-column-trains-churn-model-on-business-users-only) |
| 091 | [New products sold about a third less than forecast, launch after launch](problems/091-forecast-trained-on-current-catalog-overestimates-new-launches) |
| 092 | [Delivered orders still showed "Shipped" in the app, and support got "where is my parcel?" tickets](problems/092-string-sorted-timestamps-show-delivered-orders-as-shipped) |
| 093 | [The sampled product dashboard showed checkout conversion at 0.8% when the real number was 8%](problems/093-event-level-sampling-shows-checkout-conversion-ten-times-too-low) |
| 094 | [Every retrain of the click-trained search ranker put the same old products back at the top](problems/094-click-trained-ranker-keeps-old-top-results-because-of-position-bias) |
| 095 | [The new "you may like" carousel scored 0.60 recall@10 offline, then filled half its slots with things customers already owned and CTR dropped](problems/095-recommender-recall-counts-already-owned-items-as-hits) |
| 096 | [Fraud model's "flagged on this card in the last 24h" feature gave 0.999 AUC offline and caught about a third of fraud in production](problems/096-self-inclusive-flagged-count-feature-leaks-fraud-label) |
| 097 | [Churn model forecast 64 cancellations for the year and 220 customers actually left](problems/097-churn-model-trained-on-daily-snapshots-predicts-a-fraction-of-real-churn) |
| 098 | [Backtest said the merchant-risk rule caught 100% of fraud; live it caught about half and most flags were false alarms](problems/098-backtest-joins-features-before-they-were-published-live-recall-far-lower) |
| 099 | [Stores sold out of Easter stock on 3-6 April 2026, then sat on surplus two weeks later](problems/099-easter-holiday-flag-copied-from-last-year-forecast-misses-holiday-week) |
| 100 | [Revenue dashboard showed ₹0 for a whole day although 5,000 orders loaded and every check was green](problems/100-every-order-amount-arrived-as-zero-row-checks-passed-revenue-showed-zero) |
| 101 | [Clickstream row counts fell 92% after a log shipper upgrade, and the loader reported success](problems/101-clickstream-row-counts-fell-92-percent-after-log-shipper-upgrade) |
| 102 | [The drift monitor alerted on most features every day, the channel was muted, and a real unit bug went unnoticed](problems/102-drift-monitor-paged-every-day-on-harmless-shifts-and-the-real-break-was-muted) |
| 103 | [Semantic search returned random products after the embedding model upgrade](problems/103-semantic-search-returned-random-products-after-the-embedding-model-upgrade) |
| 104 | [New fraud model beat the old one on paper and caught less fraud in production](problems/104-new-fraud-model-beat-the-old-one-on-paper-and-caught-less-fraud-in-production) |
| 105 | [Blank income fields were the best fraud signal and mean imputation erased it: reviewers caught 7% of fraud](problems/105-blank-income-fields-were-the-best-fraud-signal-and-mean-imputation-erased-it) |
| 106 | [Coaching lifted the worst stores' scores 17 points and the uncoached worst stores rose just as much](problems/106-coaching-lifted-the-worst-stores-scores-17-points-and-the-uncoached-worst-stores-rose-just-as-much) |
| 107 | [Christmas Eve stock was forecast for December 23 because day-of-year shifted in the leap year](problems/107-christmas-eve-stock-was-forecast-for-december-23-because-day-of-year-shifted-in-the-leap-year) |
| 108 | [Anomaly detector flagged every new store as a sales spike for its first two weeks](problems/108-anomaly-detector-flagged-every-new-store-as-a-sales-spike-for-its-first-two-weeks) |
| 109 | [Lookalike audience for our best customers was nearly half lapsing customers, matched on spend alone](problems/109-lookalike-audience-matched-on-spend-alone-because-features-were-not-scaled) |
| 110 | [Fraud review queue skipped most of the riskiest payments because a few NaN scores broke the sort](problems/110-fraud-review-queue-skipped-most-of-the-riskiest-payments-because-a-few-nan-scores-broke-the-sort) |
| 111 | [Bakery baked 40 loaves a day for months while a third of customers found an empty shelf](problems/111-bakery-baked-40-loaves-a-day-for-months-while-a-third-of-customers-found-an-empty-shelf) |
| 112 | [Fraud system blocked good customers and approved fraud after the labels were renamed](problems/112-fraud-system-blocked-good-customers-and-approved-fraud-after-the-labels-were-renamed) |
| 113 | [The board report said customers kept 30 times more money in their wallets than they really did](problems/113-account-balances-summed-across-days-show-30-times-the-money) |
| 114 | [A better checkout page was thrown away because the A/B test showed "no effect" among users who never opened checkout](problems/114-ab-test-counts-users-who-never-reached-the-changed-page) |
| 115 | [Shelves were empty on most days after the forecast model with the "lowest error" went live](problems/115-forecast-chosen-by-percentage-error-orders-too-little) |
| 116 | [Four in ten A/B tests had a "winner", but the shop's numbers did not improve](problems/116-ab-test-with-twenty-metrics-finds-winners-in-useless-changes) |
| 117 | [Lifetime-spend feature dropped to zero at every backfill chunk boundary](problems/117-lifetime-spend-feature-dropped-to-zero-at-every-backfill-chunk-boundary) |
| 118 | [Age feature counted customers as 18 days before their birthday](problems/118-age-feature-counted-customers-as-18-days-before-their-birthday) |
| 119 | [Every order landed in the "unknown customer" segment after the customer file switched to CSV and IDs became strings](problems/119-every-order-landed-in-the-unknown-customer-segment-after-the-customer-file-switched-to-csv-and-ids-became-strings) |
| 120 | [Fraud alert threshold tuned for 90% precision delivered far less in production because it was tuned on training scores](problems/120-fraud-alert-threshold-tuned-for-90-percent-precision-delivered-far-less-in-production-because-it-was-tuned-on-training-scores) |
| 121 | [Users who changed their email landed in both train and test because the split hashed the email](problems/121-users-who-changed-their-email-landed-in-both-train-and-test-because-the-split-hashed-the-email) |
| 122 | [Daily revenue in the warehouse was off by hundreds of dollars because amounts were stored as float32](problems/122-daily-revenue-in-the-warehouse-was-off-by-hundreds-of-dollars-because-amounts-were-stored-as-float32) |
| 123 | [Customers who order late at night got their "time to order" reminder at noon](problems/123-late-night-customers-got-order-reminders-at-noon-because-clock-times-were-averaged-as-plain-numbers) |
| 124 | [One customer profile contained the orders of several strangers, because similar names were linked in a chain](problems/124-one-customer-profile-swallowed-strangers-because-fuzzy-name-matches-were-chained) |
| 125 | [Top movers report was all new products and one-unit sellers because growth was ranked by percent change](problems/125-top-movers-report-was-all-new-products-and-one-unit-sellers-because-growth-was-ranked-by-percent-change) |
| 126 | [New pet products were recommended as garden furniture because unknown categories used index -1](problems/126-new-pet-products-were-recommended-as-garden-furniture-because-unknown-categories-used-index-minus-one) |
| 127 | [Every Namibian customer disappeared from the Africa revenue report because "NA" was read as missing](problems/127-every-namibian-customer-disappeared-from-the-africa-revenue-report-because-na-was-read-as-missing) |
| 128 | [UK sales from the first twelve days of each month landed in the wrong month because dates were guessed one by one](problems/128-uk-sales-from-the-first-twelve-days-of-each-month-landed-in-the-wrong-month-because-dates-were-guessed-one-by-one) |
| 129 | [Customers who closed and reopened their account within minutes vanished from the warehouse because deletes were applied after upserts](problems/129-customers-who-closed-and-reopened-their-account-within-minutes-vanished-from-the-warehouse-because-deletes-were-applied-after-upserts) |
| 130 | [New checkout showed a tiny lift in the A/B test and was almost shelved because visitors were randomized per session, not per user](problems/130-new-checkout-showed-a-tiny-lift-in-the-ab-test-and-was-almost-shelved-because-visitors-were-randomized-per-session-not-per-user) |
| 131 | [Monday forecast came in 25 percent low because a day the sales pipeline was down was loaded as zero sales](problems/131-monday-forecast-came-in-25-percent-low-because-a-day-the-sales-pipeline-was-down-was-loaded-as-zero-sales) |
| 132 | [New customers' first four normal purchases were flagged as fraud because their average-spend feature started at zero](problems/132-new-customers-first-four-normal-purchases-were-flagged-as-fraud-because-their-average-spend-feature-started-at-zero) |
| 133 | [Daily revenue report showed a 60 percent drop, because it started reading the folder while the export was still writing it](problems/133-daily-revenue-report-showed-a-60-percent-drop-because-it-started-reading-the-folder-while-the-export-was-still-writing-it) |
| 134 | [In-game revenue was under-reported, because dedup treated two purchases in the same second as one retried event](problems/134-in-game-revenue-was-under-reported-because-dedup-treated-two-purchases-in-the-same-second-as-one-retried-event) |
| 135 | [Bot filter blocked real shoppers, because click-time variance computed from a sum of squares came out negative](problems/135-bot-filter-blocked-real-shoppers-because-click-time-variance-from-sum-of-squares-came-out-negative) |
| 136 | [Search variant with fewer results won the precision@10 test, because precision was divided by the number of results returned](problems/136-search-variant-with-fewer-results-won-the-precision-at-10-test-because-precision-was-divided-by-results-returned) |
| 137 | [Evaluation scored the model on users it was trained on, because train/test buckets came from Python's hash(), which changes every process](problems/137-evaluation-scored-the-model-on-users-it-was-trained-on-because-train-test-buckets-came-from-python-hash-which-changes-every-process) |
| 138 | [Revenue features dropped overnight, because the loader read CSV columns by position and the partner inserted a discount column](problems/138-revenue-features-dropped-overnight-because-the-loader-read-csv-columns-by-position-and-the-partner-inserted-a-discount-column) |
| 139 | [New search ranker "won" offline evaluation with a perfect NDCG of 1.0 while finding fewer relevant products](problems/139-new-search-ranker-won-offline-eval-while-finding-fewer-relevant-documents-because-ndcg-ignored-unretrieved-relevant-items) |
| 140 | [Churn model scored 81% in cross-validation on features that were pure noise, then predicted no better than a coin flip in production](problems/140-churn-model-scored-well-in-cross-validation-on-pure-noise-because-features-were-selected-on-the-full-dataset-first) |
| 141 | [Revenue by category showed everything as "Unknown" the morning after the product dimension was rebuilt, because surrogate keys were random UUIDs](problems/141-revenue-by-category-fell-to-unknown-after-the-product-dimension-was-rebuilt-because-surrogate-keys-were-random-uuids) |
| 142 | [The revenue-drop alert paged finance every March 1st and stayed silent through a real 10% fall, because it compared raw monthly totals](problems/142-revenue-drop-alert-fired-every-february-and-missed-a-real-10-percent-drop-because-it-compared-raw-monthly-totals) |
| 143 | [Win-back emails skipped customers who had stopped buying months ago, because the "recent spend" feature decayed per order, not per day](problems/143-win-back-emails-skipped-customers-who-had-stopped-buying-months-ago-because-the-recent-spend-feature-decayed-per-order-not-per-day) |
| 144 | [The retargeting campaign was credited with sales made before anyone clicked its ads, because attribution joined the nearest click in either direction](problems/144-ad-campaigns-were-credited-with-purchases-made-before-the-click-because-attribution-joined-the-nearest-click-in-either-direction) |
| 145 | [Ticket router scored 94% F1 while sending nine in ten billing tickets to the wrong queue, because F1 was micro-averaged](problems/145-ticket-router-scored-94-percent-f1-while-sending-nine-in-ten-billing-tickets-to-the-wrong-queue-because-f1-was-micro-averaged) |
| 146 | [Revenue from orders with no sales channel vanished from the channel report, because the group-by silently dropped missing keys](problems/146-revenue-from-orders-with-no-sales-channel-vanished-from-the-channel-report-because-the-group-by-silently-dropped-missing-keys) |
| 147 | [Daily refund rate showed 140% a week after Black Friday and under 1% on Black Friday itself, because refunds were divided by orders placed on the refund day](problems/147-daily-refund-rate-showed-140-percent-after-black-friday-because-refunds-were-divided-by-orders-placed-on-the-refund-day) |
| 148 | [Channel share report added up to 101% and was rejected by finance, because each share was rounded on its own](problems/148-channel-share-report-added-up-to-101-percent-and-was-rejected-by-finance-because-each-share-was-rounded-on-its-own) |
<!-- INDEX:END -->

## Run the tests

```bash
python run_tests.py                       # all problems
cd problems/<folder> && python -m unittest -v
```

Requires Python 3.10+. No third-party packages.

## Author

Hrishikesh Jadhav
