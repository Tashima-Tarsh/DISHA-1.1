"""Crossref scientific citation discovery with bounded public requests."""
import requests


def search_crossref(query, *, limit=5, session=None):
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
        raise ValueError("Crossref query must be 2-160 characters")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Crossref result limit must be 1-20")
    response = (session or requests).get("https://api.crossref.org/works", params={
        "query": query, "rows": limit,
        "select": "DOI,title,author,published,URL,is-referenced-by-count"},
        headers={"User-Agent": "DISHA-Research/1.1"}, timeout=20)
    response.raise_for_status()
    document = response.json()
    items = document.get("message", {}).get("items")
    if not isinstance(items, list):
        raise ValueError("Invalid Crossref response")
    records = []
    for row in items:
        if not isinstance(row.get("DOI"), str) or not row.get("title"):
            continue
        records.append({"provider": "crossref", "doi": row["DOI"],
                        "title": row["title"][0] if isinstance(row["title"], list) else row["title"],
                        "url": row.get("URL"), "published": row.get("published", {}).get("date-parts"),
                        "authors": [{"given": a.get("given"), "family": a.get("family")}
                                    for a in row.get("author", [])],
                        "cited_by_count": row.get("is-referenced-by-count"),
                        "evidence_scope": "LITERATURE_CITATION_NOT_MODEL_VALIDATION"})
    return {"status": "WORKING_VERIFIED", "provider": "crossref", "count": len(records),
            "records": records, "source": "https://github.com/CrossRef/rest-api-doc",
            "does_not_validate_or_promote_models": True}
