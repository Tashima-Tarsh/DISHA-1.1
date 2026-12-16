# Incremental archive integrity integration

Historical data only. This PR independently implements patterns reviewed in:

- CricketLogic: https://github.com/cricketlogic/cricketlogic — downloader.py blob 39ea212ae5b52178831644488e7aca75df5c5299 (MIT license inspected).
- openIPL: https://github.com/sachin-dul/openIPL — scripts/fetcher.py blob 36fb685a8a829ab9f276d0d58e1753e73ebd3727 (MIT code license inspected).
- Ultimate Ball-by-Ball Dataset: https://github.com/Ari-Adaikalam/The-Ultimate-Ball-by-Ball-Cricket-Dataset — cricket_pipeline/verify.py blob bdd5d7318483d4160c38f6f45af689fb430fcd81 (MIT license inspected).

Implementation: gl_engine/intelligence/ingest_cricsheet.py. Existing fetch function now validates ZIP structure, refuses duplicate or unsafe match members and publishes with a no-overwrite atomic link. Added explicit incremental source windows and per-match SHA-256 manifests with full versus incremental comparison. Existing artifacts are untouched. Tests use synthetic ZIPs to establish behavior, not historical match evidence. No external credentials, new service, data migration, training or runtime scheduling is introduced.

Status: targeted implementation, not full upstream port or production acceptance. Callers must choose a full archive if a complete historical refresh is required; incremental absence does not prove removal. The code records an expected gender, but does not certify gender or scorecard content during download; member hashes validate archive bytes, not independent cricket truth. CI verification is separate.
