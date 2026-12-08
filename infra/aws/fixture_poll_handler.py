"""Lambda entry point for scheduled fixture ingestion.

Uses the same packaged research runtime as the production model Lambda; this
wrapper is installed as the scheduled handler only after build verification.
"""
from index import handler

__all__ = ["handler"]
