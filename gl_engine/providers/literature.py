"""Bounded scientific literature discovery with citations, not model promotion."""
import os

import requests


def search_openalex(query, *, limit=5, session=None, timeout=20):
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 180:
        raise ValueError("Literature query must be 2-180 characters")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Literature result limit must be 1-20")
    params = {"search": query, "per-page": limit}
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    response = (session or requests).get("https://api.openalex.org/works", params=params,
                                         headers={"User-Agent": "DISHA-Research/1.1"}, timeout=timeout)
    response.raise_for_status()
    document = response.json()
    rows = document.get("results")
    if not isinstance(rows, list):
        raise ValueError("Invalid OpenAlex response")
    records = []
    for row in rows:
        if not isinstance(row.get("id"), str) or not row.get("title"):
            continue
        authors = []
        for author in row.get("authorships", []):
            name = author.get("author", {}).get("display_name")
            if name:
                authors.append(name)
        records.append({"provider": "openalex", "id": row["id"], "doi": row.get("doi"),
                        "title": row["title"], "publication_date": row.get("publication_date"),
                        "authors": authors, "cited_by_count": row.get("cited_by_count"),
                        "is_retracted": row.get("is_retracted"),
                        "open_access": (row.get("open_access") or {}).get("oa_url"),
                        "landing_page": (row.get("primary_location") or {}).get("landing_page_url"),
                        "evidence_scope": "LITERATURE_CITATION_NOT_MODEL_VALIDATION"})
    return {"status": "WORKING_VERIFIED", "provider": "openalex", "count": len(records),
            "records": records, "total_available": document.get("meta", {}).get("count"),
            "authorization": "CONFIGURED_API_KEY" if params.get("api_key") else "PUBLIC_SHARED_BUDGET",
            "source": "https://docs.openalex.org/",
            "does_not_validate_or_promote_models": True}
