import sys
from datetime import date
from pathlib import Path


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "automation" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import fetch_events  # noqa: E402


TODAY = date(2026, 12, 27)


def event(name, start, end=None, website="https://example.com/", location="Madrid, Spain"):
    return {
        "name": name,
        "eventStartDate": start and f"{start}T00:00:00",
        "eventEndDate": end and f"{end}T00:00:00",
        "location": location,
        "website": website,
    }


def test_select_events_splits_sorts_and_drops_old_ones():
    selected = fetch_events.select_events(
        [
            event("Too old", "2026-06-26"),
            event("On the cutoff", "2026-06-27"),
            event("Latest", "2026-10-17"),
            event("Later", "2027-03-01"),
            event("Ongoing", "2026-12-26", "2026-12-28"),
            event("Undated", None),
        ],
        TODAY,
    )

    assert [item["name"] for item in selected["upcoming"]] == ["Ongoing", "Later"]
    assert [item["name"] for item in selected["recent"]] == ["Latest", "On the cutoff"]


def test_select_events_cleans_fields():
    [item] = fetch_events.select_events(
        [event("Collab  Days", "2026-10-01", website="javascript:alert(1)", location=None)], TODAY
    )["recent"]

    assert item == {"name": "Collab Days", "start": "2026-10-01", "end": "2026-10-01", "location": "", "url": ""}


def test_months_before_clamps_to_the_end_of_the_month():
    assert fetch_events.months_before(date(2026, 8, 31), 6) == date(2026, 2, 28)


def test_main_keeps_the_stored_file_and_hides_the_url_on_failure(monkeypatch, tmp_path, capsys):
    output = tmp_path / "events.json"
    output.write_text("previous", encoding="utf-8")
    monkeypatch.setattr(fetch_events, "OUTPUT_FILE", output)
    monkeypatch.setenv(fetch_events.URL_VARIABLE, "not-a-url-but-secret")

    assert fetch_events.main() == 1
    assert output.read_text(encoding="utf-8") == "previous"
    assert "not-a-url-but-secret" not in "".join(capsys.readouterr())


def test_event_slug_matches_the_sessionize_address():
    assert fetch_events.event_slug("Azure Tour 2026 - Zaragoza") == "azure-tour-2026-zaragoza"
    assert fetch_events.event_slug("Málaga | Día 1") == "malaga-dia-1"


def test_select_talks_returns_only_those_of_the_speaker():
    schedule = {
        "speakers": [{"id": "a", "fullName": "Ada  Lovelace"}, {"id": "b", "fullName": "Alan Turing"}],
        "sessions": [
            {"title": "Engines", "description": "Use List<int>\r\n& more", "speakers": ["b", "a"]},
            {"title": "Machines", "description": "Other", "speakers": ["b"]},
            {"title": "Coffee", "description": None, "speakers": []},
        ],
    }

    assert fetch_events.select_talks(schedule, "Ada Lovelace") == [
        {"title": "Engines", "summary": "Use List<int> & more"}
    ]
    # Unpublished schedules answer with an object that has no sessions.
    assert fetch_events.select_talks({"EnabledPublic": False}, "Ada Lovelace") == []


def test_find_image_prefers_the_banner_and_skips_favicons(monkeypatch):
    banner = "https://cdn.sessionize.com/image/banner.png"
    pages = {
        "https://sessionize.com/with-banner/": banner,
        "https://sessionize.com/without-banner/": "https://sessionize.com/logo.png",
        "https://sessionize.com/down/": None,
        "https://cover.example/": "https://cover.example/social.png",
        "https://icon.example/": "https://icon.example/favicon-512.png",
    }
    monkeypatch.setattr(fetch_events, "find_page_image", pages.__getitem__)

    assert fetch_events.find_image("with-banner", "https://cover.example/") == banner
    assert fetch_events.find_image("without-banner", "https://cover.example/") == "https://cover.example/social.png"
    assert fetch_events.find_image("without-banner", "https://icon.example/") == ""
    assert fetch_events.find_image("without-banner", "") == ""
    assert fetch_events.find_image("down", "https://cover.example/") is None


def test_add_details_keeps_the_stored_values_when_sites_do_not_answer(monkeypatch):
    monkeypatch.setattr(fetch_events, "find_image", lambda slug, website: None)
    monkeypatch.setattr(fetch_events, "find_talks", lambda slug, speaker: [])
    talks = [{"title": "Engines", "summary": ""}]
    selected = {"upcoming": [{"name": "New", "url": ""}], "recent": [{"name": "Known", "url": ""}]}
    stored = {"upcoming": [{"name": "Known", "image": "https://x.example/a.png", "talks": talks}], "recent": []}

    sessions = [
        {"title": "Engines", "sessionUrl": "https://sessionize.com/s/ada/engines/2"},
        {"title": "Engines", "sessionUrl": "https://sessionize.com/s/ada/engines/1"},
    ]

    fetch_events.add_details(selected, stored, "Ada Lovelace", sessions)

    talks = [{"title": "Engines", "summary": "", "url": "https://sessionize.com/s/ada/engines/2"}]
    assert selected["recent"][0] == {"name": "Known", "url": "", "image": "https://x.example/a.png", "talks": talks}
    assert selected["upcoming"][0] == {"name": "New", "url": "", "image": "", "talks": []}


def test_link_talks_prefers_the_stored_link_over_sessionize():
    sessions = [{"title": title, "sessionUrl": f"https://sessionize.com/s/ada/{title}"} for title in ("Engines", "Notes")]
    stored = [{"title": "Engines", "url": "https://video.example/engines"}]

    linked = fetch_events.link_talks([{"title": "Engines"}, {"title": "Notes"}, {"title": "Other"}], stored, sessions)

    assert [talk["url"] for talk in linked] == [
        "https://video.example/engines",
        "https://sessionize.com/s/ada/Notes",
        "",
    ]
