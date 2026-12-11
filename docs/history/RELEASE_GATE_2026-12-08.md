# Release gate

Automatic deployment is intentionally disabled in this repair because the previous workflow did not publish the built backend image, suppressed deployment errors, and used a placeholder smoke test. Restore deployment only with immutable image publication, verified task revision, authenticated end-to-end smoke tests and evidence lineage checks. CI success alone is not production certification.
