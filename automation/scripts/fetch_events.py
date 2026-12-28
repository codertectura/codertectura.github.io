#!/usr/bin/env python3
"""Write the speaker's Sessionize events to ``data/events.json``.

The "Comunidad" page renders that file: every upcoming event and those held in the
last six months. The endpoint URL is secret, so it is never printed or stored.

The speaker API does not say which talk was given at which event, so the talks
come from the public schedule that Sessionize hosts for each event. The image is
the Sessionize banner of the event, or else the social preview image of its
website. Images are linked, never copied.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from calendar import monthrange
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fetch_news import find_page_image, summarize

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FILE = ROOT / "data" / "events.json"
URL_VARIABLE = "SESSIONIZE_API_URL"
RECENT_MONTHS = 6
TIMEOUT_SECONDS = 30
USER_AGENT = "Mozilla/5.0 (compatible; events-reader/1.0)"
BANNER_PREFIX = "https://cdn.sessionize.com/image/"


def months_before(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    month += 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def select_events(events: list[dict], today: date) -> dict[str, list[dict]]:
    """Split the events into upcoming and recent ones, dropping older ones."""
    cutoff = months_before(today, RECENT_MONTHS)
    upcoming: list[dict] = []
    recent: list[dict] = []
    for event in events:
        if not event.get("eventStartDate"):
            continue
        start = date.fromisoformat(event["eventStartDate"][:10])
        end = date.fromisoformat((event.get("eventEndDate") or event["eventStartDate"])[:10])
        if end < cutoff:
            continue
        website = (event.get("website") or "").strip()
        item = {
            "name": " ".join(event["name"].split()),
            "start": start.isoformat(),
            "end": end.isoformat(),
            "location": " ".join((event.get("location") or "").split()),
            "url": website if website.startswith(("https://", "http://")) else "",
        }
        (upcoming if end >= today else recent).append(item)
    upcoming.sort(key=lambda item: (item["start"], item["name"]))
    recent.sort(key=lambda item: (item["start"], item["name"]), reverse=True)
    return {"upcoming": upcoming, "recent": recent}


def event_slug(name: str) -> str:
    """Address Sessionize gives to an event by default, derived from its name."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")


def fetch_json(url: str) -> dict:
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def select_talks(schedule: dict, speaker: str) -> list[dict]:
    """Talks of the speaker in the schedule of one event."""
    ids = {
        person["id"]
        for person in schedule.get("speakers") or []
        if " ".join(person["fullName"].split()).casefold() == speaker.casefold()
    }
    return [
        {
            "title": " ".join(session["title"].split()),
            # Escaped because summarize() expects markup and this is plain text.
            "summary": summarize(escape(session.get("description") or "")),
        }
        for session in schedule.get("sessions") or []
        if ids.intersection(session["speakers"])
    ]


def find_talks(slug: str, speaker: str) -> list[dict]:
    """Empty when the organizer has not published the schedule or it cannot be read."""
    try:
        # Undocumented: it feeds the schedule site that Sessionize hosts for each event.
        return select_talks(fetch_json(f"https://{slug}.sessionize.com/api/schedule"), speaker)
    except Exception as error:  # noqa: BLE001 - one unreadable schedule must not stop the run
        print(f"::warning::No schedule for {slug} ({type(error).__name__}).", file=sys.stderr)
        return []


def lookup_image(url: str) -> str | None:
    try:
        return find_page_image(url)
    except HTTPError:  # throttled: the next run tries again
        return None


def find_image(slug: str, website: str) -> str | None:
    """Sessionize banner, or else the image of the website. ``None``: try again next run."""
    banner = lookup_image(f"https://sessionize.com/{slug}/")
    if banner is None or banner.startswith(BANNER_PREFIX):
        return banner
    image = lookup_image(website) if website else ""
    # A favicon is not a cover: the card shows the generic one instead.
    return "" if image and "favicon" in image.lower() else image


def link_talks(talks: list[dict], stored: list[dict], sessions: list[dict]) -> list[dict]:
    """Add the link of each talk by title: the stored one, or else its Sessionize page."""
    urls = {talk["title"].casefold(): talk["url"] for talk in stored if talk.get("url")}
    for session in sessions:
        if session["sessionUrl"].startswith("https://"):
            urls.setdefault(" ".join(session["title"].split()).casefold(), session["sessionUrl"])
    return [{**talk, "url": urls.get(talk["title"].casefold(), "")} for talk in talks]


def add_details(
    selected: dict[str, list[dict]], stored: dict[str, list[dict]], speaker: str, sessions: list[dict]
) -> None:
    """Fill ``image`` and ``talks``, keeping the stored values when a site does not provide them."""
    known = {item["name"]: item for group in stored.values() for item in group}
    for item in [*selected["upcoming"], *selected["recent"]]:
        previous = known.get(item["name"], {})
        slug = event_slug(item["name"])
        image = find_image(slug, item["url"])
        item["image"] = previous.get("image", "") if image is None else image
        known_talks = previous.get("talks", [])
        item["talks"] = link_talks(find_talks(slug, speaker) or known_talks, known_talks, sessions)


def main() -> int:
    url = os.environ.get(URL_VARIABLE, "").strip()
    if not url:
        print(f"::error::{URL_VARIABLE} is not set.", file=sys.stderr)
        return 1

    try:
        profile = fetch_json(url)
        events = profile["events"]
        speaker = " ".join(f"{profile['speaker']['firstName']} {profile['speaker']['lastName']}".split())
        if not events:
            raise ValueError("no events")
        selected = select_events(events, datetime.now(timezone.utc).date())
    except Exception as error:  # Only the type: the message may carry the secret URL.
        print(f"::error::Sessionize capture failed ({type(error).__name__}); nothing was written.", file=sys.stderr)
        return 1

    stored = json.loads(OUTPUT_FILE.read_text(encoding="utf-8")) if OUTPUT_FILE.exists() else {}
    add_details(selected, stored, speaker, profile["sessions"])
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    content = json.dumps(selected, ensure_ascii=False, indent=2) + "\n"
    OUTPUT_FILE.write_text(content, encoding="utf-8", newline="\n")
    print(f"upcoming={len(selected['upcoming'])} recent={len(selected['recent'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
