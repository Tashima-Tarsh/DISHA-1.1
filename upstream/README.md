# XithSense upstream boundary

Upstream: https://github.com/vincenzo-afk/xithsense
Pinned revision: 32ab36ac5738cf621f73180ceb1aed1548fafaa1
License: MIT (see XITHSENSE-LICENSE).

Initialize the isolated reference checkout with `git submodule update --init upstream/xithsense`.
Do not import upstream application modules directly into production: they depend on their own PostgreSQL, credentials, estimated credit and ownership defaults, and probable-XI policies. DISHA retains Cognito, Athena, S3, native scoring, and WebGL.

Integration contract: preserve canonical player IDs, strict historical cutoffs, observed credits and ownership, separate pre-toss evidence from final XI, and distinguish incomplete simulated points from verified fantasy points. The match-preparation API and lineup API are native adapters; model training, live-feed authorization, human-rule validation and ensemble promotion remain separate release gates. No upstream provider credentials are added.

Updates: review upstream diffs, advance the submodule only via PR, reproduce tests, validate adapter contracts and historical backtests. Never automatically deploy a new upstream revision.
