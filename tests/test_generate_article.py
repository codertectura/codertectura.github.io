"""Offline tests for the Phase-2 grounding + body-image changes in
``generate_article.py``.

No network is performed. Runnable with ``python -m pytest tests/`` (from the repo
root) or directly with ``python tests/test_generate_article.py``.
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import yaml

# The automation scripts are plain modules (no package); make them importable.
_SCRIPTS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "automation", "scripts")
)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import generate_article as ga  # noqa: E402

NOW_ISO = "2026-06-24T15:03:58+00:00"


def test_cover_folder_matches_dated_filename_without_changing_permalink_slug():
    article = {"title": "Presupuesto de latencia", "slug": "presupuesto-de-latencia",
               "description": "Latencia de una petición", "body_markdown": "Medición por etapa."}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        output = root / "outputs"
        spec = root / "images.json"
        env = {"GITHUB_OUTPUT": str(output), "BODY_IMAGES_FILE": str(spec), "POSTS_DIR": tmp,
               "AOAI_TOKEN": "offline", "AOAI_ENDPOINT": "https://example.invalid",
               "AOAI_TEXT_DEPLOYMENT": "offline", "ARTICLE_TOPIC": article["title"]}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["generate_article"]), \
             patch.object(ga, "_http_chat_json", return_value=(article, "", json.dumps(article))):
            ga.main()

        outputs = dict(line.split("=", 1) for line in output.read_text(encoding="utf-8").splitlines())
        post, = root.glob("*.md")
        front = yaml.safe_load(post.read_text(encoding="utf-8").split("---", 2)[1])
        assert Path(outputs["path"]) == Path(json.loads(spec.read_text(encoding="utf-8"))["post_path"]) == post
        assert front["slug"] == outputs["slug"] == article["slug"]
        assert post.stem == f"{front['date'][:10]}-{article['slug']}"
        assert outputs["images_dir"] == f"static/images/{post.stem}"
        assert outputs["cover_url"] == front["image"] == f"/images/{post.stem}/cover.png"
        assert outputs["cover_path"] == f"static{front['image']}"


def _source(url, *, title="T", date="2026-06-20", kind="primary", images=None, excerpt=None):
    """Build a SOURCES_FILE-shaped raw source entry."""
    entry = {"url": url, "title": title, "published_date": date, "kind": kind}
    if images is not None:
        entry["images"] = images
    if excerpt is not None:
        entry["excerpt"] = excerpt
    return entry


# -----------------------------------------------------------------------------
# Source validation + parsing (UNTRUSTED file input, allowlist defence in depth).
# -----------------------------------------------------------------------------


def test_validate_source_keeps_allowlisted_and_sanitises():
    record = ga.validate_source(
        _source(
            "https://devblogs.microsoft.com/dotnet/post",
            title="Novedades  en\n.NET",
            images=[{"url": "https://devblogs.microsoft.com/img.png", "description": "x"}],
        )
    )
    assert record is not None
    assert record["host"] == "devblogs.microsoft.com"
    assert record["title"] == "Novedades en .NET"  # whitespace collapsed
    assert record["kind"] == "primary"
    assert record["images"][0]["url"] == "https://devblogs.microsoft.com/img.png"


def test_validate_source_drops_off_allowlist_host():
    assert ga.validate_source(_source("https://example.com/x")) is None
    assert ga.validate_source(_source("https://microsoft.com.evil.example/x")) is None
    assert ga.validate_source({"title": "no url"}) is None


def test_validate_source_drops_off_allowlist_image_candidates():
    record = ga.validate_source(
        _source(
            "https://learn.microsoft.com/doc",
            images=[
                {"url": "https://evil.example/x.png", "description": "bad"},
                "https://learn.microsoft.com/ok.png",
            ],
        )
    )
    assert record is not None
    # Only the allowlisted image candidate survives.
    assert [img["url"] for img in record["images"]] == ["https://learn.microsoft.com/ok.png"]


def test_parse_sources_caps_dedupes_and_filters():
    raw = {
        "sources": [
            _source("https://learn.microsoft.com/a"),
            _source("https://learn.microsoft.com/a"),  # duplicate
            _source("https://example.com/bad"),  # off-allowlist
            _source("https://github.blog/b"),
            _source("https://azure.microsoft.com/c"),
            _source("https://devblogs.microsoft.com/d"),
            _source("https://techcommunity.microsoft.com/e"),
            _source("https://microsoft.com/f"),  # 6th valid -> over MAX_SOURCES
        ]
    }
    sources = ga.parse_sources(raw)
    urls = [s["url"] for s in sources]
    assert len(sources) == ga.MAX_SOURCES == 5
    assert "https://example.com/bad" not in urls
    assert urls.count("https://learn.microsoft.com/a") == 1


def test_load_sources_tolerates_absent_and_malformed(monkeypatch=None):
    # Absent env -> [].
    saved = os.environ.pop("SOURCES_FILE", None)
    try:
        assert ga.load_sources() == []
        with tempfile.TemporaryDirectory() as tmp:
            # Malformed JSON -> [] (warn, no crash).
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as handle:
                handle.write("{ not json ")
            os.environ["SOURCES_FILE"] = bad
            assert ga.load_sources() == []

            # Bare list payload -> validated list.
            good = os.path.join(tmp, "good.json")
            with open(good, "w", encoding="utf-8") as handle:
                json.dump([_source("https://learn.microsoft.com/a")], handle)
            os.environ["SOURCES_FILE"] = good
            loaded = ga.load_sources()
            assert len(loaded) == 1 and loaded[0]["url"] == "https://learn.microsoft.com/a"
    finally:
        if saved is None:
            os.environ.pop("SOURCES_FILE", None)
        else:
            os.environ["SOURCES_FILE"] = saved


def test_load_article_topic_prefers_explicit_value_and_supports_file(tmp_path):
    topic_file = tmp_path / "topic.txt"
    topic_file.write_text("Tema desde el ledger\n", encoding="utf-8")

    assert ga.load_article_topic("Tema manual", str(topic_file)) == "Tema manual"
    assert ga.load_article_topic("", str(topic_file)) == "Tema desde el ledger"


def test_build_sources_block_surfaces_images_and_excerpt():
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    title="Post",
                    excerpt="var x = 1;\nConsole.WriteLine(x);",
                    images=[
                        {"url": "https://devblogs.microsoft.com/diagram.png", "description": "diagram"}
                    ],
                )
            ]
        }
    )
    block = ga.build_sources_block(sources)
    assert ga.UNTRUSTED_OPEN in block and ga.UNTRUSTED_CLOSE in block
    assert "https://devblogs.microsoft.com/dotnet/post" in block
    # Image URL is now SURFACED so the model can echo back EXACTLY one (still inside
    # the UNTRUSTED block, and re-validated against the provided set afterwards).
    assert "https://devblogs.microsoft.com/diagram.png" in block
    assert "diagram" in block  # image description shared
    assert "Console.WriteLine" in block  # excerpt surfaced for code grounding
    assert ga.build_sources_block([]) == ""


# -----------------------------------------------------------------------------
# Body-image contract validation.
# -----------------------------------------------------------------------------


def test_normalise_placeholder_variants():
    assert ga.normalise_placeholder("{{img:diagram1}}") == "{{img:diagram1}}"
    assert ga.normalise_placeholder("  {{ img : d_1 }} ") == "{{img:d_1}}"
    assert ga.normalise_placeholder("bare-id") == "{{img:bare-id}}"
    assert ga.normalise_placeholder("has spaces") is None
    assert ga.normalise_placeholder(None) is None


def test_select_body_images_ai_valid_and_missing_prompt():
    body = "Intro.\n\n{{img:good}}\n\nMore.\n\n{{img:bad}}\n"
    raw = [
        {"placeholder": "{{img:good}}", "type": "ai", "alt": "a", "caption": "c", "prompt_en": "a robot"},
        {"placeholder": "{{img:bad}}", "type": "ai", "alt": "a", "caption": "c"},  # no prompt
    ]
    specs = ga.select_body_images(raw, body_markdown=body, sources=[])
    assert len(specs) == 1
    assert specs[0]["placeholder"] == "{{img:good}}"
    assert specs[0]["type"] == "ai"
    assert specs[0]["prompt_en"] == "a robot"


def test_select_body_images_source_baked_with_image_url():
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    images=["https://devblogs.microsoft.com/diagram.png"],
                )
            ]
        }
    )
    body = "Texto.\n\n{{img:src1}}\n"
    raw = [
        {
            "placeholder": "{{img:src1}}",
            "type": "source",
            "alt": "diagrama",
            "caption": "pie",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
        }
    ]
    specs = ga.select_body_images(raw, body_markdown=body, sources=sources)
    assert len(specs) == 1
    spec = specs[0]
    assert spec["type"] == "source"
    assert spec["image_url"] == "https://devblogs.microsoft.com/diagram.png"  # baked by orchestrator
    assert spec["host"] == "devblogs.microsoft.com"
    assert spec["source_url"] == "https://devblogs.microsoft.com/dotnet/post"


def test_select_body_images_source_accepts_model_image_url():
    # The model now MAY name a concrete image_url; it is accepted only when it is
    # EXACTLY one of the provided, allowlisted candidates for the cited source.
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    images=[
                        "https://devblogs.microsoft.com/a.png",
                        "https://devblogs.microsoft.com/b.png",
                    ],
                )
            ]
        }
    )
    body = "Texto.\n\n{{img:src1}}\n"
    raw = [
        {
            "placeholder": "{{img:src1}}",
            "type": "source",
            "alt": "diagrama",
            "caption": "pie",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
            "image_url": "https://devblogs.microsoft.com/b.png",  # the model's explicit choice
        }
    ]
    specs = ga.select_body_images(raw, body_markdown=body, sources=sources)
    assert len(specs) == 1
    assert specs[0]["image_url"] == "https://devblogs.microsoft.com/b.png"  # honoured, not the first
    assert specs[0]["source_url"] == "https://devblogs.microsoft.com/dotnet/post"


def test_select_body_images_source_drops_unprovided_or_offallowlist_image_url():
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    images=["https://devblogs.microsoft.com/a.png"],
                )
            ]
        }
    )
    body = "Texto.\n\n{{img:s1}}\n\n{{img:s2}}\n"
    # (1) image_url not among the provided candidates for that source -> drop.
    raw_unprovided = [
        {
            "placeholder": "{{img:s1}}",
            "type": "source",
            "alt": "x",
            "caption": "y",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
            "image_url": "https://devblogs.microsoft.com/UNPROVIDED.png",
        }
    ]
    assert ga.select_body_images(raw_unprovided, body_markdown=body, sources=sources) == []
    # (2) off-allowlist image_url -> drop (never substituted).
    raw_off = [
        {
            "placeholder": "{{img:s2}}",
            "type": "source",
            "alt": "x",
            "caption": "y",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
            "image_url": "https://evil.example/x.png",
        }
    ]
    assert ga.select_body_images(raw_off, body_markdown=body, sources=sources) == []


def test_select_body_images_multiple_distinct_from_same_source():
    # Aggressive extraction (owner pref): several images from the SAME source are
    # allowed, but each must be DISTINCT. Without an explicit image_url the
    # orchestrator bakes the next UNUSED allowlisted candidate; once the candidates
    # run out, further source figures for that source are dropped.
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    images=[
                        "https://devblogs.microsoft.com/a.png",
                        "https://devblogs.microsoft.com/b.png",
                        "https://devblogs.microsoft.com/c.png",
                    ],
                )
            ]
        }
    )
    body = (
        "Uno.\n\n{{img:s1}}\n\nDos.\n\n{{img:s2}}\n\nTres.\n\n{{img:s3}}\n\n"
        "Cuatro.\n\n{{img:s4}}\n"
    )
    raw = [
        {
            "placeholder": f"{{{{img:s{n}}}}}",
            "type": "source",
            "alt": "a",
            "caption": "c",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
        }
        for n in (1, 2, 3, 4)
    ]
    specs = ga.select_body_images(raw, body_markdown=body, sources=sources)
    image_urls = [s["image_url"] for s in specs]
    # The three distinct candidates are baked in order; the 4th figure has no unused
    # image left for that source and is dropped.
    assert image_urls == [
        "https://devblogs.microsoft.com/a.png",
        "https://devblogs.microsoft.com/b.png",
        "https://devblogs.microsoft.com/c.png",
    ]


def test_select_body_images_source_drops_duplicate_image_url():
    # The same exact source image must never back two different figures.
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    images=[
                        "https://devblogs.microsoft.com/a.png",
                        "https://devblogs.microsoft.com/b.png",
                    ],
                )
            ]
        }
    )
    body = "Uno.\n\n{{img:s1}}\n\nDos.\n\n{{img:s2}}\n"
    raw = [
        {
            "placeholder": "{{img:s1}}",
            "type": "source",
            "alt": "a",
            "caption": "c",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
            "image_url": "https://devblogs.microsoft.com/a.png",
        },
        {
            "placeholder": "{{img:s2}}",
            "type": "source",
            "alt": "a",
            "caption": "c",
            "source_url": "https://devblogs.microsoft.com/dotnet/post",
            "image_url": "https://devblogs.microsoft.com/a.png",  # duplicate -> dropped
        },
    ]
    specs = ga.select_body_images(raw, body_markdown=body, sources=sources)
    assert len(specs) == 1
    assert specs[0]["image_url"] == "https://devblogs.microsoft.com/a.png"


def test_select_body_images_source_drops_invented_source_url_even_with_image_url():
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    images=["https://devblogs.microsoft.com/a.png"],
                )
            ]
        }
    )
    body = "Texto.\n\n{{img:s}}\n"
    raw = [
        {
            "placeholder": "{{img:s}}",
            "type": "source",
            "alt": "x",
            "caption": "y",
            "source_url": "https://devblogs.microsoft.com/INVENTED",  # not a provided source
            "image_url": "https://devblogs.microsoft.com/a.png",
        }
    ]
    assert ga.select_body_images(raw, body_markdown=body, sources=sources) == []


def test_select_body_images_drops_source_not_in_provided_sources():
    sources = ga.parse_sources(
        {"sources": [_source("https://learn.microsoft.com/a", images=["https://learn.microsoft.com/i.png"])]}
    )
    body = "Texto.\n\n{{img:s}}\n"
    # source_url is allowlisted but was NOT one of the provided sources -> drop.
    raw = [
        {
            "placeholder": "{{img:s}}",
            "type": "source",
            "alt": "x",
            "caption": "y",
            "source_url": "https://learn.microsoft.com/OTHER",
        }
    ]
    assert ga.select_body_images(raw, body_markdown=body, sources=sources) == []


def test_select_body_images_drops_source_without_image_candidate():
    sources = ga.parse_sources({"sources": [_source("https://learn.microsoft.com/a")]})  # no images
    body = "Texto.\n\n{{img:s}}\n"
    raw = [
        {
            "placeholder": "{{img:s}}",
            "type": "source",
            "alt": "x",
            "caption": "y",
            "source_url": "https://learn.microsoft.com/a",
        }
    ]
    assert ga.select_body_images(raw, body_markdown=body, sources=sources) == []


def test_select_body_images_requires_placeholder_in_body():
    body = "No placeholder here.\n"
    raw = [{"placeholder": "{{img:x}}", "type": "ai", "alt": "a", "caption": "c", "prompt_en": "p"}]
    assert ga.select_body_images(raw, body_markdown=body, sources=[]) == []


def test_apply_body_image_placeholders_strips_unkept_only():
    body = "Intro.\n\n{{img:keep}}\n\nMiddle.\n\n{{img:drop}}\n\nEnd.\n"
    specs = [{"placeholder": "{{img:keep}}"}]
    out = ga.apply_body_image_placeholders(body, specs)
    assert "{{img:keep}}" in out
    assert "{{img:drop}}" not in out
    assert "\n\n\n" not in out  # blank runs collapsed


# -----------------------------------------------------------------------------
# Full document assembly: grounding provenance + backward compatibility.
# -----------------------------------------------------------------------------


def _front_matter(document):
    assert document.startswith("---\n")
    closing = document.index("\n---", 3)
    return yaml.safe_load(document[4:closing])


def test_build_document_grounded_with_body_images():
    sources = ga.parse_sources(
        {
            "sources": [
                _source(
                    "https://devblogs.microsoft.com/dotnet/post",
                    title="Origen",
                    images=["https://devblogs.microsoft.com/d.png"],
                )
            ]
        }
    )
    article = {
        "title": "Novedades de .NET",
        "slug": "novedades-net",
        "description": "Una descripción.",
        "categories": [".NET"],
        "tags": ["dotnet", "azure"],
        "image_prompt": "A clean abstract illustration about .NET news.",
        "body_markdown": "Intro.\n\n{{img:fig}}\n\nDesarrollo del artículo.\n",
        "body_images": [
            {
                "placeholder": "{{img:fig}}",
                "type": "source",
                "alt": "diagrama",
                "caption": "pie",
                "source_url": "https://devblogs.microsoft.com/dotnet/post",
            }
        ],
    }
    slug, document, image_prompt, specs = ga.build_document(
        article, deployment="gpt-5.4-mini", now_iso=NOW_ISO, sources=sources, want_body_images=True
    )
    assert slug == "novedades-net"
    assert image_prompt == "A clean abstract illustration about .NET news."
    assert len(specs) == 1 and specs[0]["image_url"] == "https://devblogs.microsoft.com/d.png"

    front = _front_matter(document)
    assert front["ai"]["sources"][0]["url"] == "https://devblogs.microsoft.com/dotnet/post"
    assert front["ai"]["sources"][0]["published_date"] == "2026-06-20"
    # The kept placeholder remains for the resolver to swap.
    assert "{{img:fig}}" in document


def test_build_document_backward_compatible_without_sources():
    # No sources and body images disabled (manual flow): placeholders stripped,
    # no ai.sources key, no specs.
    article = {
        "title": "Tema manual",
        "description": "desc",
        "body_markdown": "Texto.\n\n{{img:orphan}}\n\nFin.\n",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
        "body_images": [
            {"placeholder": "{{img:orphan}}", "type": "ai", "alt": "a", "caption": "c", "prompt_en": "p"}
        ],
    }
    slug, document, image_prompt, specs = ga.build_document(
        article, deployment="gpt-5.4-mini", now_iso=NOW_ISO
    )
    assert specs == []
    assert "{{img:orphan}}" not in document  # stripped -> no raw token shipped
    front = _front_matter(document)
    assert "sources" not in front["ai"]
    assert front["draft"] is True


def test_build_document_grounded_sources_without_images_or_excerpt():
    # A grounded run whose sources carry NO images and NO excerpt (older ledger /
    # hand-authored SOURCES_FILE) must still produce a valid draft and a buildable
    # UNTRUSTED block.
    sources = ga.parse_sources(
        {"sources": [_source("https://learn.microsoft.com/a", title="Doc")]}
    )
    assert sources[0]["images"] == [] and sources[0]["excerpt"] == ""
    article = {
        "title": "Tema sin imágenes",
        "description": "desc",
        "body_markdown": "Cuerpo del artículo.\n",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
    }
    slug, document, image_prompt, specs = ga.build_document(
        article,
        deployment="gpt-5.4-mini",
        now_iso=NOW_ISO,
        sources=sources,
        want_body_images=True,
    )
    assert specs == []
    front = _front_matter(document)
    assert front["ai"]["sources"][0]["url"] == "https://learn.microsoft.com/a"
    block = ga.build_sources_block(sources)
    assert ga.UNTRUSTED_OPEN in block  # builds fine with empty images/excerpt


# -----------------------------------------------------------------------------
# Prose-link allowlist validation (Rai R2): neutralise off-allowlist links while
# leaving code, relative links and allowlisted links verbatim.
# -----------------------------------------------------------------------------


def test_neutralise_offallowlist_inline_link_keeps_text():
    body = "Mira [este recurso](https://evil.example/post) para más detalles."
    out = ga.neutralise_offallowlist_links(body)
    assert "este recurso" in out  # visible text kept
    assert "evil.example" not in out  # off-allowlist URL dropped
    assert "](" not in out  # the link markup is gone


def test_neutralise_keeps_allowlisted_and_relative_links():
    body = (
        "Según [la doc](https://learn.microsoft.com/dotnet) y "
        "[la guía](/posts/guia) lo veréis claro."
    )
    assert ga.neutralise_offallowlist_links(body) == body  # untouched


def test_neutralise_autolink_offallowlist_becomes_inert_code():
    body = "Fuente dudosa: <https://evil.example/y>."
    out = ga.neutralise_offallowlist_links(body)
    assert "`https://evil.example/y`" in out  # inert code, not a live link
    assert "<https://evil.example/y>" not in out


def test_neutralise_keeps_allowlisted_autolink():
    body = "Oficial: <https://github.blog/post>."
    assert ga.neutralise_offallowlist_links(body) == body


def test_neutralise_leaves_fenced_code_links_verbatim():
    body = (
        "Texto previo con [malo](https://evil.example/a).\n"
        "```python\n"
        'requests.get("https://evil.example/in-code")\n'
        "# ver [ref](https://evil.example/b)\n"
        "```\n"
        "Y un [malo2](https://evil.example/c) después."
    )
    out = ga.neutralise_offallowlist_links(body)
    # Links inside the fence are preserved verbatim...
    assert 'requests.get("https://evil.example/in-code")' in out
    assert "[ref](https://evil.example/b)" in out
    # ...while prose links outside the fence are neutralised (text kept, link gone).
    assert "](https://evil.example/a)" not in out
    assert "](https://evil.example/c)" not in out
    assert "malo" in out and "malo2" in out


def test_neutralise_leaves_indented_code_links_verbatim():
    body = (
        "Ejemplo:\n\n"
        "    curl [x](https://evil.example/i)\n\n"
        "Fin del [parrafo](https://evil.example/p)."
    )
    out = ga.neutralise_offallowlist_links(body)
    assert "[x](https://evil.example/i)" in out  # indented code untouched
    assert "](https://evil.example/p)" not in out  # prose link neutralised


def test_neutralise_does_not_mangle_image_syntax():
    # Image markup ![alt](url) must NOT be reduced to bare alt text (the negative
    # lookbehind on '!'); body images are handled by the image pipeline, not here.
    body = "![diagrama](https://evil.example/img.png)"
    assert ga.neutralise_offallowlist_links(body) == body


def test_build_document_neutralises_offallowlist_body_link():
    article = {
        "title": "Tema",
        "description": "desc",
        "body_markdown": "Intro con [enlace](https://evil.example/x) dudoso.\n",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
    }
    _slug, document, _prompt, _specs = ga.build_document(
        article, deployment="gpt-5.4-mini", now_iso=NOW_ISO
    )
    assert "evil.example" not in document  # off-allowlist link stripped from the draft
    assert "enlace" in document  # visible text preserved


def test_capitalise_markdown_list_and_quote_starts_basic():
    body = (
        "- primer punto\n"
        "1. segundo punto\n"
        "> cita en minuscula\n"
        "texto normal\n"
    )
    out = ga.capitalise_markdown_list_and_quote_starts(body)
    assert "- Primer punto" in out
    assert "1. Segundo punto" in out
    assert "> Cita en minuscula" in out
    assert "texto normal" in out  # non-list/non-quote lines unchanged


def test_capitalise_markdown_list_and_quote_starts_skips_code():
    body = (
        "- primer punto\n"
        "```md\n"
        "- no tocar dentro del bloque\n"
        "> tampoco tocar esta cita\n"
        "```\n"
        "    - tampoco tocar este codigo indentado\n"
    )
    out = ga.capitalise_markdown_list_and_quote_starts(body)
    assert "- Primer punto" in out
    assert "- no tocar dentro del bloque" in out
    assert "> tampoco tocar esta cita" in out
    assert "    - tampoco tocar este codigo indentado" in out


def test_build_document_capitalises_lists_and_quotes():
    article = {
        "title": "Tema",
        "description": "desc",
        "body_markdown": "- primer bullet\n\n> cita en minuscula\n",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
    }
    _slug, document, _prompt, _specs = ga.build_document(
        article, deployment="gpt-5.4-mini", now_iso=NOW_ISO
    )
    assert "- Primer bullet" in document
    assert "> Cita en minuscula" in document


# -----------------------------------------------------------------------------
# Image-URL denylist hook (Rai R4): an optional post-incident kill-switch.
# -----------------------------------------------------------------------------


def test_validate_source_images_drops_denylisted(monkeypatch=None):
    saved = os.environ.get("IMAGE_URL_DENYLIST")
    try:
        os.environ["IMAGE_URL_DENYLIST"] = "tracker"
        kept = ga._validate_source_images(
            [
                "https://learn.microsoft.com/clean.png",
                "https://learn.microsoft.com/tracker/pixel.png",  # denylisted substring
            ]
        )
        assert [img["url"] for img in kept] == ["https://learn.microsoft.com/clean.png"]
        # Unset -> both kept (default behaviour unchanged).
        os.environ.pop("IMAGE_URL_DENYLIST", None)
        both = ga._validate_source_images(
            [
                "https://learn.microsoft.com/clean.png",
                "https://learn.microsoft.com/tracker/pixel.png",
            ]
        )
        assert len(both) == 2
    finally:
        if saved is None:
            os.environ.pop("IMAGE_URL_DENYLIST", None)
        else:
            os.environ["IMAGE_URL_DENYLIST"] = saved


# -----------------------------------------------------------------------------
# Two-pass voice/code polish merge (_merge_polished): prose-only, structure-safe.
# -----------------------------------------------------------------------------


def test_generation_prompts_require_deliberate_bold_emphasis():
    expected_rule = "Use Markdown bold (**...**) deliberately"

    assert expected_rule in ga.SYSTEM_PROMPT_DRAFT
    assert expected_rule in ga.SYSTEM_PROMPT_POLISH
    for prompt in (ga.SYSTEM_PROMPT_DRAFT, ga.SYSTEM_PROMPT_POLISH):
        assert "one or two short, decisive phrases per major section" in prompt
        assert "never bold a whole paragraph" in prompt


def test_generation_prompts_share_the_single_cover_brief_spec():
    from _cover_style import COVER_BRIEF_SPEC

    # Both passes embed the exact same cover art-direction brief, once each,
    # so the draft and polish instructions can never drift apart again.
    assert ga.SYSTEM_PROMPT_DRAFT.count(COVER_BRIEF_SPEC) == 1
    assert ga.SYSTEM_PROMPT_POLISH.count(COVER_BRIEF_SPEC) == 1


def test_generation_prompts_require_substantial_prose_and_integrated_links():
    for prompt in (ga.SYSTEM_PROMPT_DRAFT, ga.SYSTEM_PROMPT_POLISH):
        assert "most prose paragraphs should contain 4-7 purposeful sentences" in prompt
        assert "Add depth, not length for its own sake" in prompt
        assert "Never pad the text, restate the same point" in prompt
        assert "Integrate each source link into meaningful words of the sentence" in prompt
        assert "([fuente](url))" in prompt
        assert "short paragraphs" not in prompt


def test_merge_polished_overwrites_prose_keeps_structure():
    draft = {
        "title": "Borrador",
        "slug": "borrador-net",
        "description": "desc vieja",
        "tags": ["a"],
        "categories": ["Azure"],
        "image_prompt": "A cinematic cover.",
        "body_markdown": "Intro.\n\n{{img:fig}}\n\nCuerpo.\n",
        "body_images": [
            {"placeholder": "{{img:fig}}", "type": "ai", "alt": "a", "caption": "c", "prompt_en": "p"}
        ],
    }
    refined = {
        "title": "Título con voz",
        "description": "desc nueva y mejor",
        "tags": ["dotnet", "azure"],
        "categories": ["Inteligencia Artificial"],
        "body_markdown": "Intro con gancho.\n\n{{img:fig}}\n\nCuerpo afilado.\n",
        "slug": "otro-slug",
        "image_prompt": (
            "Una llave de latón abre una caja negra de software y revela un mecanismo "
            "modular en movimiento. Fotografía publicitaria cálida, composición "
            "asimétrica y foco central preparado para un recorte panorámico."
        ),
        "body_images": [],
    }
    merged = ga._merge_polished(draft, refined)
    # Prose fields updated...
    assert merged["title"] == "Título con voz"
    assert merged["description"] == "desc nueva y mejor"
    assert merged["tags"] == ["dotnet", "azure"]
    assert merged["categories"] == ["Inteligencia Artificial"]
    assert "Cuerpo afilado." in merged["body_markdown"]
    assert "llave de latón" in merged["image_prompt"]
    # ...structure preserved from the draft, never from the polish output.
    assert merged["slug"] == "borrador-net"
    assert merged["body_images"] == draft["body_images"]
    # Inputs are not mutated.
    assert draft["title"] == "Borrador"


def test_merge_polished_rejects_invalid_cover_prompt_lengths():
    draft = {"image_prompt": "Portada original."}

    too_short = ga._merge_polished(draft, {"image_prompt": "Portada genérica."})
    too_long = ga._merge_polished(
        draft,
        {"image_prompt": "x" * (ga.MAX_COVER_PROMPT_CHARS + 1)},
    )

    assert too_short["image_prompt"] == "Portada original."
    assert too_long["image_prompt"] == "Portada original."


def test_merge_polished_keeps_draft_body_when_placeholder_dropped():
    draft = {
        "title": "T",
        "description": "d",
        "body_markdown": "Intro.\n\n{{img:fig}}\n\nCuerpo.\n",
        "body_images": [
            {"placeholder": "{{img:fig}}", "type": "ai", "alt": "a", "caption": "c", "prompt_en": "p"}
        ],
    }
    refined = {
        "title": "T2",
        # The polish output lost the {{img:fig}} placeholder -> body must be rejected.
        "body_markdown": "Intro reescrita sin el marcador.\n\nCuerpo.\n",
    }
    merged = ga._merge_polished(draft, refined)
    assert merged["title"] == "T2"  # other prose still applies
    assert merged["body_markdown"] == draft["body_markdown"]  # body kept (placeholder safe)


def test_merge_polished_ignores_invalid_or_empty_fields():
    draft = {
        "title": "Original",
        "description": "desc",
        "tags": ["x"],
        "categories": ["Azure"],
        "body_markdown": "Cuerpo.\n",
    }
    refined = {
        "title": "   ",          # blank -> ignored
        "description": 123,       # wrong type -> ignored
        "tags": [],               # empty list -> ignored
        "categories": "Azure",    # wrong type -> ignored
        "body_markdown": "",      # empty -> ignored
    }
    merged = ga._merge_polished(draft, refined)
    assert merged["title"] == "Original"
    assert merged["description"] == "desc"
    assert merged["tags"] == ["x"]
    assert merged["categories"] == ["Azure"]
    assert merged["body_markdown"] == "Cuerpo.\n"


def test_merge_polished_non_dict_refined_returns_draft_copy():
    draft = {"title": "T", "body_markdown": "B\n"}
    merged = ga._merge_polished(draft, None)
    assert merged == draft
    assert merged is not draft  # a copy, not the same object


# -----------------------------------------------------------------------------
# Article-type classification + deterministic hands-on code gate (technical
# articles): strict enum, TECHNICAL_CODE_REQUIREMENT injection, fenced-block and
# placeholder validation, ai.article_type provenance.
# -----------------------------------------------------------------------------


def test_normalise_article_type_fails_closed_to_business():
    assert ga.normalise_article_type("technical") == "technical"
    assert ga.normalise_article_type(" TECHNICAL ") == "technical"
    assert ga.normalise_article_type("business") == "business"
    for invalid in (None, "", "opinion", 7, ["technical"]):
        assert ga.normalise_article_type(invalid) == "business"


def test_load_code_ideas_tolerates_absent_malformed_and_caps():
    saved = os.environ.get("CODE_IDEAS_FILE")
    try:
        # Absent -> [].
        os.environ.pop("CODE_IDEAS_FILE", None)
        assert ga.load_code_ideas() == []
        # Nonexistent path -> [] (warns, never raises).
        os.environ["CODE_IDEAS_FILE"] = os.path.join(
            tempfile.gettempdir(), "codertectura-missing-code-ideas.json"
        )
        assert ga.load_code_ideas() == []
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8"
        ) as handle:
            handle.write("{not json")
            malformed_path = handle.name
        os.environ["CODE_IDEAS_FILE"] = malformed_path
        assert ga.load_code_ideas() == []
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8"
        ) as handle:
            json.dump(
                [
                    "Deploy the agent with azd up",
                    12345,
                    "  Query traces from the SDK  ",
                    "Enable redaction in tracing settings",
                    "A fourth valid idea dropped by the cap",
                ],
                handle,
            )
            ideas_path = handle.name
        os.environ["CODE_IDEAS_FILE"] = ideas_path
        assert ga.load_code_ideas() == [
            "Deploy the agent with azd up",
            "Query traces from the SDK",
            "Enable redaction in tracing settings",
        ]
    finally:
        if saved is None:
            os.environ.pop("CODE_IDEAS_FILE", None)
        else:
            os.environ["CODE_IDEAS_FILE"] = saved
        for path in (locals().get("malformed_path"), locals().get("ideas_path")):
            if path and os.path.exists(path):
                os.unlink(path)


def test_technical_code_requirement_mandates_the_hands_on_contract():
    fragment = ga.TECHNICAL_CODE_REQUIREMENT
    assert "AT LEAST 2" in fragment
    assert "Antes de empezar" in fragment
    assert "expected output" in fragment
    assert "language tag" in fragment
    assert "setup -> core action -> verify" in fragment
    assert "IN SPANISH" in fragment
    assert "stay in English" in fragment
    assert "FORBIDDEN" in fragment
    assert "Before answering, review the code" in fragment


def test_call_foundry_injects_technical_requirement_only_for_technical():
    captured = {}

    def fake_http(**kwargs):
        captured["user_content"] = kwargs["user_content"]
        return (
            {"title": "t", "description": "d", "body_markdown": "b"},
            "",
            '{"title": "t"}',
        )

    saved = ga._http_chat_json
    ga._http_chat_json = fake_http
    try:
        ga.call_foundry(
            endpoint="https://example.services.ai.azure.com",
            deployment="gpt-5.4-mini",
            token="test-token",
            topic="Tema técnico",
            max_completion_tokens=100,
            timeout=5.0,
            article_type="technical",
            code_ideas=["Provision the environment with azd up", "Verify with az show"],
        )
        assert ga.TECHNICAL_CODE_REQUIREMENT in captured["user_content"]
        assert "Provision the environment with azd up" in captured["user_content"]
        # The final instruction still closes the message.
        assert captured["user_content"].rstrip().endswith(
            "Reply only with the specified JSON object."
        )

        ga.call_foundry(
            endpoint="https://example.services.ai.azure.com",
            deployment="gpt-5.4-mini",
            token="test-token",
            topic="Tema de negocio",
            max_completion_tokens=100,
            timeout=5.0,
            article_type="business",
            code_ideas=["an idea that must not leak"],
        )
        assert ga.TECHNICAL_CODE_REQUIREMENT not in captured["user_content"]
        assert "an idea that must not leak" not in captured["user_content"]

        # Default (no classification) behaves as business.
        ga.call_foundry(
            endpoint="https://example.services.ai.azure.com",
            deployment="gpt-5.4-mini",
            token="test-token",
            topic="Tema sin clasificar",
            max_completion_tokens=100,
            timeout=5.0,
        )
        assert ga.TECHNICAL_CODE_REQUIREMENT not in captured["user_content"]
    finally:
        ga._http_chat_json = saved


_CLEAN_TECHNICAL_BODY = """\
Introducción al despliegue.

### Antes de empezar

Necesitas la Azure CLI 2.75 y permisos de Contributor.

```bash
az group create --name rg-codertectura-blog --location westeurope
```

Deberías ver el JSON del grupo con "provisioningState": "Succeeded".

```csharp
var builder = DistributedApplication.CreateBuilder(args);
// Registramos el proyecto de la API para el descubrimiento de servicios.
builder.AddProject<Projects.CodertecturaApi>("api");
builder.Build().Run();
```

Cierre del artículo.
"""


def test_extract_fenced_code_blocks_captures_language_and_code():
    blocks = ga.extract_fenced_code_blocks(_CLEAN_TECHNICAL_BODY)
    assert [block["language"] for block in blocks] == ["bash", "csharp"]
    assert "az group create" in blocks[0]["code"]
    assert "DistributedApplication" in blocks[1]["code"]
    # Untagged and tilde fences are still extracted (language empty when untagged).
    mixed = "```\nplain\n```\n\n~~~yaml\nkey: value\n~~~\n"
    blocks = ga.extract_fenced_code_blocks(mixed)
    assert [block["language"] for block in blocks] == ["", "yaml"]


def test_validate_technical_code_passes_with_real_examples():
    assert ga.validate_technical_code(_CLEAN_TECHNICAL_BODY) == []


def test_validate_technical_code_fails_when_blocks_are_missing():
    no_code = "Un artículo técnico sin ningún bloque de código.\n"
    errors = ga.validate_technical_code(no_code)
    assert len(errors) == 1
    assert "at least 2" in errors[0]

    one_block = "Intro.\n\n```bash\naz account show\n```\n\nFin.\n"
    errors = ga.validate_technical_code(one_block)
    assert any("at least 2" in error for error in errors)


def test_article_passes_use_high_reasoning(monkeypatch):
    calls = []

    def complete(self, messages, **kwargs):
        calls.append(kwargs)
        return {"output": [], "text": "{}", "tool_calls": [], "incomplete_reason": ""}

    monkeypatch.setattr(ga.FoundryChatClient, "complete", complete)
    options = dict(endpoint="https://example.invalid", deployment="offline", token="offline",
                   max_completion_tokens=100, timeout=1.0)
    ga.call_foundry(**options, topic="Tema")
    ga.polish_article(**options, draft={"title": "Tema", "body_markdown": "Texto"})
    assert [call["reasoning_effort"] for call in calls] == ["high", "high"]


def test_polish_cannot_replace_the_technical_implementation_with_terminal_output(monkeypatch):
    draft = {"title": "Despliegue", "body_markdown": _CLEAN_TECHNICAL_BODY}
    command_and_output = "```bash\naz group list\n```\n\n```text\n[]\n```"
    assert any("at least 2" in error for error in ga.validate_technical_code(command_and_output))
    assert not ga.validate_technical_code(_CLEAN_TECHNICAL_BODY + "\n```text\nReady\n```\n")
    messages = []

    def polish(**kwargs):
        messages.append(kwargs["user_content"])
        return {"body_markdown": command_and_output}, "", "{}"

    monkeypatch.setattr(ga, "_http_chat_json", polish)
    options = dict(endpoint="https://example.invalid", deployment="offline", token="offline",
                   draft=draft, max_completion_tokens=100, timeout=1.0)
    assert ga.polish_article(**options, article_type="technical") == draft
    assert ga.TECHNICAL_CODE_REQUIREMENT in messages[-1]
    assert ga.polish_article(**options, article_type="business")["body_markdown"] == command_and_output
    assert ga.TECHNICAL_CODE_REQUIREMENT not in messages[-1]


def test_validate_technical_code_fails_on_untagged_fences():
    body = (
        "Intro.\n\n```bash\naz account show\n```\n\n"
        "```\ndotnet run\n```\n\nFin.\n"
    )
    errors = ga.validate_technical_code(body)
    assert any("missing a language tag" in error for error in errors)
    # Only one tagged block -> the minimum is also unmet.
    assert any("at least 2" in error for error in errors)


def test_validate_technical_code_fails_on_empty_fences():
    # Tagged but empty fences are not runnable examples: they must never satisfy
    # the hands-on minimum.
    body = "Intro.\n\n```bash\n```\n\n```csharp\n\n```\n\nFin.\n"
    errors = ga.validate_technical_code(body)
    assert any("are empty" in error for error in errors)
    assert any("at least 2" in error for error in errors)


def test_validate_technical_code_accepts_tagged_tilde_fences_and_crlf():
    # Tagged ~~~ fences satisfy the gate exactly like ``` fences.
    tilde_body = (
        "Intro.\n\n~~~bash\naz account show\n~~~\n\n"
        "~~~csharp\nvar total = pedidos.Count;\n~~~\n\nFin.\n"
    )
    assert ga.validate_technical_code(tilde_body) == []
    # CRLF line endings never break fence detection.
    crlf_body = (
        "```bash\r\naz account show\r\n```\r\n\r\n"
        "```bash\r\naz group list\r\n```\r\n"
    )
    assert ga.validate_technical_code(crlf_body) == []


def test_validate_technical_code_indented_blocks_do_not_count():
    # Indented (non-fenced) code never satisfies the >=2 tagged-fence minimum.
    body = (
        "Intro.\n\n    az group create --name rg-demo\n    dotnet run\n\n"
        "```bash\naz account show\n```\n\nFin.\n"
    )
    errors = ga.validate_technical_code(body)
    assert any("at least 2" in error for error in errors)


def test_validate_technical_code_flags_placeholder_tokens():
    body = (
        "Intro.\n\n"
        "```bash\naz keyvault secret set --vault-name <YOUR_VAULT> --name secret\n```\n\n"
        "```csharp\n// TODO: rellenar\nvar client = new FooClient(\"REPLACE_ME\");\n```\n\n"
        "Fin.\n"
    )
    errors = ga.validate_technical_code(body)
    joined = " ".join(errors)
    assert "<YOUR" in joined
    assert "TODO" in joined
    assert "REPLACE_ME" in joined

    # 'your-' prefixes and standalone foo/bar identifiers are flagged too.
    body2 = "```bash\naz group delete --name your-resource-group\n```\n\n```python\nfoo = bar\n```\n"
    errors2 = ga.validate_technical_code(body2)
    assert any("your-" in error for error in errors2)
    assert any("foo/bar" in error for error in errors2)


def test_validate_technical_code_ignores_spanish_todo_and_substrings():
    # Lowercase Spanish "todo" in comments and substrings like "food"/"barra"
    # must NOT trip the placeholder scan; prose outside code is never scanned.
    body = (
        "TODO el mundo escribe prosa; aquí no se valida.\n\n"
        "```bash\n# Con esto queda todo listo para desplegar\naz staticwebapp list\n```\n\n"
        "```csharp\n// La barra de progreso usa foodDeliveryService\nvar total = pedidos.Count;\n```\n"
    )
    assert ga.validate_technical_code(body) == []


def test_build_document_technical_gate_fails_hard_without_code():
    article = {
        "title": "Tema técnico sin código",
        "slug": "tema-tecnico-sin-codigo",
        "description": "desc",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
        "body_markdown": "Solo prosa, sin ningún bloque de código.\n",
    }
    try:
        ga.build_document(
            article,
            deployment="gpt-5.4-mini",
            now_iso=NOW_ISO,
            article_type="technical",
        )
    except SystemExit as exc:
        assert exc.code == 1
    else:
        raise AssertionError("expected the technical code gate to fail hard")


def test_build_document_records_article_type_in_front_matter():
    article = {
        "title": "Despliegue paso a paso",
        "slug": "despliegue-paso-a-paso",
        "description": "desc",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
        "body_markdown": _CLEAN_TECHNICAL_BODY,
    }
    _slug, document, _prompt, _specs = ga.build_document(
        article,
        deployment="gpt-5.4-mini",
        now_iso=NOW_ISO,
        article_type="technical",
    )
    assert _front_matter(document)["ai"]["article_type"] == "technical"

    # Default (manual/legacy flow) records the permissive classification.
    business_article = {
        "title": "Tema manual",
        "description": "desc",
        "categories": ["Azure"],
        "tags": ["azure"],
        "image_prompt": "Cover.",
        "body_markdown": "Prosa sin código.\n",
    }
    _slug, document, _prompt, _specs = ga.build_document(
        business_article, deployment="gpt-5.4-mini", now_iso=NOW_ISO
    )
    assert _front_matter(document)["ai"]["article_type"] == "business"


def _run_all():
    """Tiny runner so the file also works under plain ``python``."""
    failures = 0
    for name, func in sorted(globals().items()):
        if name.startswith("test_") and callable(func):
            try:
                func()
                print(f"PASS {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
            except Exception as exc:  # noqa: BLE001 - surface any error in the runner
                failures += 1
                print(f"ERROR {name}: {exc!r}")
    if failures:
        print(f"\n{failures} test(s) failed")
        raise SystemExit(1)
    print("\nAll tests passed")


if __name__ == "__main__":
    _run_all()


# --- Categories and tags -------------------------------------------------------


def test_terms_outside_the_blog_taxonomy_are_limited():
    assert ga.select_categories(["azure", "Cloud", ".NET", "Azure"]) == ["Azure", ".NET"]
    assert ga.select_tags(["Azure", "github copilot", "Aspire", "Bicep", "C#"]) == ["GitHub Copilot", "Aspire", "C#"]


def test_prompts_list_the_blog_taxonomy():
    for prompt in (ga.SYSTEM_PROMPT_DRAFT, ga.SYSTEM_PROMPT_POLISH):
        assert prompt.count(ga.TAXONOMY_RUBRIC) == 1
        assert all(term in prompt for term in (*ga.BLOG_CATEGORIES, *ga.BLOG_TAGS))


def test_published_articles_use_the_blog_categories():
    posts = Path(__file__).resolve().parents[1] / "content" / "posts"
    for post in posts.glob("2*.md"):
        front_matter = yaml.safe_load(post.read_text(encoding="utf-8-sig").split("\n---", 1)[0].lstrip("-"))
        assert set(front_matter["categories"]) <= set(ga.BLOG_CATEGORIES), post.name
        assert not set(front_matter.get("tags") or []) & set(ga.BLOG_CATEGORIES), post.name
