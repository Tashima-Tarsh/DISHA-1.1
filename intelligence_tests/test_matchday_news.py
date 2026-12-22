"""Matchday news: parsing, classification, ownership extraction, leakage guard."""
from gl_engine.intelligence.matchday_news import classify_item, fetch_matchday_news, news_for_player, parse_feed

FEED = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Virat Kohli doubtful with hamstring injury for T20 clash</title>
<link>https://example.com/a</link><pubDate>Mon, 21 Dec 2026 10:00:00 GMT</pubDate>
<description>Kohli picked up an injury; selected by 82% of teams in fantasy contests.</description></item>
<item><title>Pat Cummins returns after recovery, cleared to play</title>
<link>https://example.com/b</link><pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate>
<description>Fit again.</description></item>
</channel></rss>"""


def test_parse_and_classify():
    items = parse_feed(FEED, source_url="test")
    assert len(items) == 2 and items[0]["published_at"].startswith("2026-12-21")
    c = classify_item(items[0], roster_names=("Virat Kohli", "Pat Cummins"))
    assert "injury" in c["categories"] and c["players_matched"] == ["Virat Kohli"]
    assert c["ownership_mention"]["ownership_pct_stated"] == 82.0
    c2 = classify_item(items[1], roster_names=("Pat Cummins",))
    assert "fitness_return" in c2["categories"] and c2["ownership_mention"] is None


def test_leakage_guard_as_of():
    recs = [classify_item(i, ("Virat Kohli",)) for i in parse_feed(FEED)]
    hits = news_for_player(recs, "Virat Kohli", as_of="2026-12-21T12:00:00+00:00")
    assert len(hits) == 1
    hits2 = news_for_player(recs, "Pat Cummins", as_of="2026-12-21T12:00:00+00:00")
    assert hits2 == []  # published after cutoff -> excluded


def test_fetch_errors_are_recorded_not_hidden(monkeypatch):
    import gl_engine.intelligence.matchday_news as mn
    monkeypatch.setattr(mn, "_fetch", lambda url, timeout=30: (_ for _ in ()).throw(OSError("boom")))
    r = fetch_matchday_news(["anything"], timeout=1)
    assert r["records"] and "fetch_error" in r["records"][0]
