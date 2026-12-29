#!/usr/bin/env python3
"""Aggregate the configured RSS/Atom feeds into ``static/news.json``.

The file is both the history and the data the "Noticias" page reads. Most feeds
only expose their latest entries, so every run merges what it finds with what is
already stored and drops whatever is older than the retention window.

``image`` is absent until the lookup for an article has been done, and empty when
the article has none, so each article page is requested at most once.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parents[2]
FEEDS_FILE = ROOT / "automation" / "rss-feeds.yaml"
OUTPUT_FILE = ROOT / "static" / "news.json"

RETENTION = timedelta(days=90)
# Two entries with the same title published this close together are one article.
SAME_ARTICLE_WINDOW = timedelta(days=3)
SUMMARY_CHARS = 300
MAX_TAGS = 3
MAX_FEED_BYTES = 20 * 1024 * 1024
MAX_PAGE_BYTES = 2 * 1024 * 1024
TIMEOUT_SECONDS = 30
WORKERS = 8
# TechCommunity answers 429 to parallel page requests, so the pages of one host
# are requested one at a time.
PAGE_DELAY_SECONDS = 1
BACKOFF_SECONDS = 60
USER_AGENT = "Mozilla/5.0 (compatible; feed-reader/1.0)"

# Labels shown on the page. An area missing here falls back to its identifier.
AREA_LABELS = {
    "microsoft-news": "Microsoft",
    "azure-platform": "Azure",
    "azure-infrastructure": "Infraestructura",
    "azure-applications": "Aplicaciones",
    "azure-data": "Datos",
    "dotnet-and-tooling": ".NET y herramientas",
    "devops-and-github": "DevOps y GitHub",
    "identity-and-security": "Identidad y seguridad",
    "business-applications": "Negocio",
    "ai-platform": "IA",
    "community-dotnet": "Comunidad .NET",
    "community-azure": "Comunidad Azure",
}

TRACKING_PARAMS = re.compile(r"^(utm_.*|wt\.mc_id|ocid|source)$", re.IGNORECASE)
IGNORED_IMAGES = re.compile(
    r"gravatar\.com|/avatar|/images/core/emoji|/smilies/|feedburner|/pixel\.|1x1", re.IGNORECASE
)
# Some community feeds mix forum messages with articles. TechCommunity marks
# them in the URL (/m-p/, /td-p/); replies are also titled "Re: ...".
FORUM_URL = re.compile(r"/(?:m-p|td-p)/\d+")
REPLY_TITLE = re.compile(r"^re:\s", re.IGNORECASE)
# WordPress footer that names the source blog.
FEED_FOOTER = re.compile(r"\s*The post .{0,300}? appeared first on .*$", re.DOTALL)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.images: list[str] = []
        self._hidden = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in ("script", "style"):
            self._hidden += 1
        elif tag == "img" and attributes.get("src") and attributes.get("width") != "1":
            self.images.append(attributes["src"])
        self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._hidden = max(0, self._hidden - 1)

    def handle_data(self, data):
        if not self._hidden:
            self.parts.append(data)


class _MetaImage(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.image = ""

    def handle_starttag(self, tag, attrs):
        if tag != "meta" or self.image:
            return
        attributes = dict(attrs)
        name = (attributes.get("property") or attributes.get("name") or "").lower()
        if name in ("og:image", "og:image:url", "twitter:image"):
            self.image = attributes.get("content") or ""


def _extract(markup: str) -> _TextExtractor:
    extractor = _TextExtractor()
    extractor.feed(markup)
    extractor.close()
    return extractor


def plain_text(markup: str) -> str:
    return " ".join("".join(_extract(markup).parts).split())


def summarize(markup: str) -> str:
    text = FEED_FOOTER.sub("", plain_text(markup))
    if len(text) <= SUMMARY_CHARS:
        return text
    return text[:SUMMARY_CHARS].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def clean_url(url: str) -> str:
    """Return an http(s) URL without tracking parameters, or an empty string."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def url_key(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.netloc}{parts.path.rstrip('/')}?{parts.query}".lower()


def title_key(title: str) -> str:
    return re.sub(r"\W+", " ", title.casefold()).strip()


def image_url(url: str, base: str) -> str:
    """Absolute https URL for an image, or an empty string when it is unusable."""
    if not url or url.startswith("data:"):
        return ""
    try:
        parts = urlsplit(urljoin(base, url.strip()))
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""
    absolute = urlunsplit(("https", parts.netloc, parts.path, parts.query, ""))
    return "" if IGNORED_IMAGES.search(absolute) else absolute


def parse_date(value: str) -> datetime | None:
    value = value.strip()
    for parser in (parsedate_to_datetime, lambda v: datetime.fromisoformat(v.replace("Z", "+00:00"))):
        try:
            date = parser(value)
        except (TypeError, ValueError, IndexError):
            continue
        if date is not None:
            date = date if date.tzinfo else date.replace(tzinfo=timezone.utc)
            return date.astimezone(timezone.utc)
    return None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse_entry(node: ET.Element, area: str) -> dict | None:
    fields: dict[str, str] = {}
    tags: list[str] = []
    link, media = "", ""
    for child in node.iter():
        if child is node:
            continue
        name = _local_name(child.tag)
        text = (child.text or "").strip()
        if name == "link":
            if not link and child.get("rel", "alternate") == "alternate":
                link = child.get("href") or text
        elif name == "category":
            tag = plain_text(child.get("term") or child.get("label") or text)
            if tag and tag.casefold() not in (t.casefold() for t in tags):
                tags.append(tag)
        elif name in ("thumbnail", "content", "enclosure") and child.get("url"):
            kind = f"{child.get('type', '')} {child.get('medium', '')}"
            if not media and (name == "thumbnail" or "image" in kind):
                media = child.get("url")
        elif text:
            fields.setdefault(name, text)

    url = clean_url(link or fields.get("guid", ""))
    title = plain_text(fields.get("title", ""))
    date = next(
        (d for key in ("pubdate", "published", "date", "updated") if (d := parse_date(fields.get(key, "")))),
        None,
    )
    if not url or not title or not date or FORUM_URL.search(url) or REPLY_TITLE.match(title):
        return None

    body = fields.get("encoded") or fields.get("content") or ""
    teaser = fields.get("description") or fields.get("summary") or body
    item = {
        "url": url,
        "title": title,
        "date": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summarize(teaser),
        "tags": tags[:MAX_TAGS],
        "areas": [area],
    }
    candidates = [media, *_extract(body or teaser).images]
    image = next((found for c in candidates if (found := image_url(c, url))), "")
    if image:
        item["image"] = image
    return item


def parse_feed(payload: bytes, area: str) -> list[dict]:
    root = ET.fromstring(payload.lstrip())
    entries = (node for node in root.iter() if _local_name(node.tag) in ("item", "entry"))
    return [item for node in entries if (item := _parse_entry(node, area))]


def merge(stored: list[dict], incoming: list[dict], now: datetime) -> list[dict]:
    """Return one entry per article inside the retention window, newest first."""
    cutoff = now - RETENTION
    # Entries dated ahead of time show up once their date arrives.
    horizon = now + timedelta(days=1)
    merged: list[dict] = []
    by_url: dict[str, dict] = {}
    by_title: dict[str, list[dict]] = {}

    for item in (*stored, *incoming):
        date = parse_date(item["date"])
        if not cutoff <= date <= horizon:
            continue
        url, title = url_key(item["url"]), title_key(item["title"])
        match = by_url.get(url) or next(
            (m for m in by_title.get(title, []) if abs(parse_date(m["date"]) - date) <= SAME_ARTICLE_WINDOW),
            None,
        )
        if match is None:
            match = dict(item, tags=list(item["tags"]), areas=list(item["areas"]))
            merged.append(match)
            by_title.setdefault(title, []).append(match)
        else:
            match["areas"] += [a for a in item["areas"] if a not in match["areas"]]
            known = {t.casefold() for t in match["tags"]}
            match["tags"] = (match["tags"] + [t for t in item["tags"] if t.casefold() not in known])[:MAX_TAGS]
            if item.get("image") and not match.get("image"):
                match["image"] = item["image"]
        by_url[url] = match

    return sorted(merged, key=lambda item: (item["date"], item["url"]), reverse=True)


def download(url: str, limit: int) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read(limit)


def find_page_image(url: str) -> str | None:
    """Social preview image of a page. ``None`` means: try again next run.

    Raises ``HTTPError`` on 429 so that the caller can slow down.
    """
    try:
        page = download(url, MAX_PAGE_BYTES).decode("utf-8", errors="replace")
        meta = _MetaImage()
        meta.feed(page)
    except HTTPError as error:
        if error.code == 429:
            raise
        return None if error.code >= 500 else ""
    except Exception:  # noqa: BLE001 - one unreachable page must not stop the run
        return None
    return image_url(meta.image, url)


def add_page_images(items: list[dict]) -> None:
    """Fill ``image`` for articles of a single host, backing off when throttled."""
    for item in items:
        for attempt in (1, 2):
            try:
                image = find_page_image(item["url"])
                break
            except HTTPError:
                if attempt == 2:
                    return  # still throttled: the rest waits for the next run
                time.sleep(BACKOFF_SECONDS)
        if image is not None:
            item["image"] = image
        time.sleep(PAGE_DELAY_SECONDS)


def fetch_feed(source: tuple[str, str]) -> list[dict] | None:
    area, url = source
    try:
        return parse_feed(download(url, MAX_FEED_BYTES), area)
    except Exception as error:  # noqa: BLE001 - one broken feed must not stop the run
        print(f"::warning::Feed failed: {url} ({type(error).__name__}: {error})", file=sys.stderr)
        return None


def load_sources(path: Path) -> list[tuple[str, str]]:
    catalog = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [(entry["area"], url) for entry in catalog for url in entry["feeds"]]


def render(items: list[dict], areas: list[str]) -> str:
    """One article per line, so daily diffs stay readable."""
    labels = {area: AREA_LABELS.get(area, area) for area in areas}
    rows = ",\n".join(json.dumps(item, ensure_ascii=False) for item in items)
    return f'{{"areas": {json.dumps(labels, ensure_ascii=False)},\n"items": [\n{rows}\n]}}\n'


def report_feeds(sources: list[tuple[str, str]], results: list[list[dict] | None]) -> None:
    print("::group::Feed results")
    for (area, url), result in zip(sources, results):
        if result is None:
            outcome = "FAILED"
        elif result:
            outcome = f"{len(result)} entries, latest {max(item['date'] for item in result)[:10]}"
        else:
            outcome = "0 entries"
        print(f"[{area}] {url}: {outcome}")
    print("::endgroup::", flush=True)


def report_new_items(stored: list[dict], items: list[dict]) -> None:
    known = {url_key(item["url"]) for item in stored}
    new = [item for item in items if url_key(item["url"]) not in known]
    print(f"::group::New articles ({len(new)})")
    for item in new:
        # Titles are third-party text: "##[" would start a workflow command.
        title = item["title"].replace("##[", "## [")
        print(f"{item['date'][:10]} [{', '.join(item['areas'])}] {title} - {item['url']}")
    print("::endgroup::", flush=True)


def main(argv: list[str] | None = None) -> int:
    arguments = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    arguments.add_argument("--dry-run", action="store_true", help="fetch and report without writing")
    options = arguments.parse_args(argv)

    sources = load_sources(FEEDS_FILE)
    stored = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))["items"] if OUTPUT_FILE.exists() else []

    with ThreadPoolExecutor(WORKERS) as pool:
        results = list(pool.map(fetch_feed, sources))
        report_feeds(sources, results)
        failed = sum(1 for result in results if result is None)
        if failed == len(sources):
            print("::error::Every feed failed; nothing was written.", file=sys.stderr)
            return 1
        incoming = [item for result in results if result for item in result]
        items = merge(stored, incoming, datetime.now(timezone.utc))

        report_new_items(stored, items)
        print(f"feeds={len(sources)} failed={failed} stored={len(stored)} total={len(items)}", flush=True)
        if options.dry_run:
            return 0

        pending = [item for item in items if "image" not in item]
        hosts: dict[str, list[dict]] = {}
        for item in pending:
            hosts.setdefault(urlsplit(item["url"]).netloc, []).append(item)
        print("::group::Image lookups")
        for (host, group), _ in zip(hosts.items(), pool.map(add_page_images, hosts.values())):
            found = sum(1 for item in group if item.get("image"))
            retry = sum(1 for item in group if "image" not in item)
            print(f"{host}: {len(group)} pages, {found} with image, {retry} to retry next run", flush=True)
        print("::endgroup::")

    print(f"page_lookups={len(pending)} with_image={sum(1 for i in items if i.get('image'))}")
    areas = list(dict.fromkeys(area for area, _ in sources))
    temporary = OUTPUT_FILE.with_suffix(".tmp")
    temporary.write_text(render(items, areas), encoding="utf-8", newline="\n")
    temporary.replace(OUTPUT_FILE)
    return 0


if __name__ == "__main__":
    # A title the console cannot encode must not stop the run.
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
