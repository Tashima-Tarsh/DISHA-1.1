"""Exact geometry adapter for the archived 20-contest ranked XI sources."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from refit_20contests_ec2 import MATCH_FILES
from parse_hero11_pdfs_v2 import parse_pdf_file


def _parse_single_pdf(path):
    result = parse_pdf_file(path)
    return ([(rank, list(players)) for rank, _, players in result["rows"]],
            result["meta"]["members_reported"], result["meta"]["pages"])
