import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError

import pytest


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "automation" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import fetch_news as news  # noqa: E402


NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)

RSS = b"""<?xml version="1.0"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel>
  <item>
    <title>Agents &amp;amp; tools</title>
    <link>https://example.com/agents/?utm_source=rss&amp;id=7</link>
    <pubDate>Fri, 25 Dec 2026 10:00:00 +0000</pubDate>
    <category>AI</category>
    <category>ai</category>
    <description>&lt;p&gt;Hello &lt;b&gt;world&lt;/b&gt;. The post Agents appeared first on Some Blog.&lt;/p&gt;</description>
    <content:encoded>&lt;img src="https://secure.gravatar.com/avatar/x"&gt;&lt;img src="/cover.png"&gt;</content:encoded>
  </item>
  <item>
    <title>Forum question</title>
    <link>https://techcommunity.microsoft.com/t5/windows/a-question/m-p/123</link>
    <pubDate>Fri, 25 Dec 2026 10:00:00 +0000</pubDate>
  </item>
  <item>
    <title>Script link</title>
    <link>javascript:alert(1)</link>
    <pubDate>Fri, 25 Dec 2026 10:00:00 +0000</pubDate>
  </item>
</channel>
</rss>"""

ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Release notes</title>
    <link rel="alternate" href="https://example.org/release"/>
    <updated>2026-12-26T00:00:00Z</updated>
    <published>2026-12-20T00:00:00Z</published>
    <category term="Tooling"/>
    <summary>Short summary</summary>
  </entry>
</feed>"""


def article(url, title="Title", date="2026-12-20T00:00:00Z", tags=(), areas=("a",), **extra):
    return {"url": url, "title": title, "date": date, "summary": "", "tags": list(tags), "areas": list(areas), **extra}


def test_parse_rss_cleans_fields_and_skips_unusable_entries():
    [item] = news.parse_feed(RSS, "ai-platform")

    assert item == {
        "url": "https://example.com/agents/?id=7",
        "title": "Agents & tools",
        "date": "2026-12-25T10:00:00Z",
        "summary": "Hello world.",
        "tags": ["AI"],
        "areas": ["ai-platform"],
        "image": "https://example.com/cover.png",
    }


def test_parse_atom_prefers_publication_date_and_leaves_image_pending():
    [item] = news.parse_feed(ATOM, "tools")

    assert item["date"] == "2026-12-20T00:00:00Z"
    assert item["tags"] == ["Tooling"]
    assert "image" not in item


def test_merge_keeps_one_instance_per_article():
    stored = [article("https://example.com/post", areas=["a"], image="https://example.com/i.png")]
    incoming = [
        article("http://example.com/post/", tags=["AI"], areas=["b"]),
        # Same title one day later under another address: a cross-post.
        article("https://other.example.com/post", date="2026-12-21T00:00:00Z", areas=["c"]),
        # Same title weeks apart: a recurring headline, not a duplicate.
        article("https://example.com/monthly", date="2026-11-01T00:00:00Z"),
    ]

    merged = news.merge(stored, incoming, NOW)

    assert [item["url"] for item in merged] == ["https://example.com/post", "https://example.com/monthly"]
    assert merged[0]["areas"] == ["a", "b", "c"]
    assert merged[0]["tags"] == ["AI"]
    assert merged[0]["image"] == "https://example.com/i.png"


def test_merge_drops_expired_and_future_entries():
    stored = [article("https://example.com/old", title="Old", date="2026-09-01T00:00:00Z")]
    incoming = [article("https://example.com/future", title="Future", date="2027-01-06T00:00:00Z")]

    assert news.merge(stored, incoming, NOW) == []


@pytest.mark.parametrize("code, expected", [(403, ""), (404, ""), (503, None)])
def test_find_page_image_only_retries_transient_errors(monkeypatch, code, expected):
    def fail(url, limit):
        raise HTTPError(url, code, "error", None, None)

    monkeypatch.setattr(news, "download", fail)

    assert news.find_page_image("https://example.com/post") == expected


def test_find_page_image_reads_social_preview(monkeypatch):
    page = b'<meta property="og:image" content="http://cdn.example.com/a.jpg">'
    monkeypatch.setattr(news, "download", lambda url, limit: page)

    assert news.find_page_image("https://example.com/post") == "https://cdn.example.com/a.jpg"


def test_every_configured_area_has_a_label():
    assert {area for area, _ in news.load_sources(news.FEEDS_FILE)} <= set(news.AREA_LABELS)


def test_main_keeps_history_when_every_feed_fails(monkeypatch, tmp_path):
    output = tmp_path / "news.json"
    output.write_text('{"items": []}', encoding="utf-8")
    monkeypatch.setattr(news, "OUTPUT_FILE", output)
    monkeypatch.setattr(news, "fetch_feed", lambda source: None)

    assert news.main([]) == 1
    assert output.read_text(encoding="utf-8") == '{"items": []}'


def test_main_reports_feeds_new_articles_and_image_lookups(monkeypatch, tmp_path, capsys):
    date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stored = article("https://example.com/old", title="Old", date=date, image="")
    fresh = article("https://example.com/new", title="New ##[error]", date=date)
    results = {"ok": [stored, fresh], "empty": [], "broken": None}
    output = tmp_path / "news.json"
    output.write_text(news.render([stored], ["a"]), encoding="utf-8")
    monkeypatch.setattr(news, "OUTPUT_FILE", output)
    monkeypatch.setattr(news, "PAGE_DELAY_SECONDS", 0)
    monkeypatch.setattr(news, "load_sources", lambda path: [("a", name) for name in results])
    monkeypatch.setattr(news, "fetch_feed", lambda source: results[source[1]])
    monkeypatch.setattr(news, "find_page_image", lambda url: "https://example.com/cover.png")

    assert news.main([]) == 0

    log = capsys.readouterr().out.splitlines()
    assert f"[a] ok: 2 entries, latest {date[:10]}" in log
    assert "[a] empty: 0 entries" in log
    assert "[a] broken: FAILED" in log
    assert "::group::New articles (1)" in log
    assert f"{date[:10]} [a] New ## [error] - https://example.com/new" in log
    assert "example.com: 1 pages, 1 with image, 0 to retry next run" in log
    assert log.count("::endgroup::") == 3
