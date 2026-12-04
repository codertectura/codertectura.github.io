#!/usr/bin/env python3
"""Generate a cover image for a CODERTECTURA post with Azure AI Foundry.

Increment 2 of the AI article pipeline. Reads the image prompt produced by
``generate_article.py`` and calls the Foundry v1 image-generation API, writing a
PNG to the path given by ``COVER_PATH`` (``static/images/<article-stem>/cover.png``).

Design notes
------------
* The script NEVER calls the Azure CLI. The workflow acquires a data-plane bearer
  token (``az account get-access-token``) via OIDC/UAMI and passes it in via the
  ``AOAI_TOKEN`` environment variable, so the credential stays out of argv.
* The bearer token is only ever used in the Authorization header; it is never
  printed, exported or written to step outputs/logs.
* The prompt is read from a file (``IMAGE_PROMPT_FILE``) so multi-line text never
  travels through the shell/argv.
* The Foundry response may carry the image inline as ``b64_json`` or as a
  short-lived ``url``; both are handled.
* On any network/parse/validation error the script exits non-zero with a clear,
  secret-free message so the workflow fails CLOSED (no PR without a valid cover).

Inputs (environment variables only)
------------------------------------
AOAI_ENDPOINT           Foundry endpoint, e.g. https://asi-relv-blog.services.ai.azure.com/
AOAI_IMAGE_DEPLOYMENT   Image deployment name, e.g. MAI-Image-2.5.
AOAI_TOKEN              Required. Pre-acquired bearer token (env ONLY).
COVER_PATH             Required. Output file path under the article's dated image folder.
IMAGE_PROMPT_FILE      Path to a UTF-8 file holding the image prompt.
IMAGE_PROMPT           Inline fallback prompt if IMAGE_PROMPT_FILE is absent/empty.
AOAI_IMAGE_SIZE        Image size. Default: 1024x1024.
AOAI_IMAGE_TIMEOUT     HTTP timeout in seconds. Default: 300.

Output
------
* Writes the image bytes to ``COVER_PATH`` (creating parent directories).
* Prints the path and byte count.
"""

from __future__ import annotations

import json
import os
import sys
from typing import NoReturn

from _cover_style import COVER_STYLE_SUFFIX
from _foundry import FoundryError, FoundryImageClient

# The cover art direction lives in _cover_style.py (single source of truth
# shared with the article prompts in generate_article.py). COVER_STYLE_SUFFIX
# carries only the format rules the article's brief cannot know — medium, safe
# area, full-bleed canvas, quiet lower portion, no text or faces — while the
# brief owns the concept, subject, setting and palette. It intentionally
# diverges from the schematic BODY_STYLE_SUFFIX in resolve_body_images.py.


def fail(message: str) -> NoReturn:
    """Print a secret-free error to stderr and exit non-zero."""
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_prompt() -> str:
    """Return the image prompt from IMAGE_PROMPT_FILE or IMAGE_PROMPT, or fail."""
    prompt_file = os.environ.get("IMAGE_PROMPT_FILE", "").strip()
    if prompt_file:
        try:
            with open(prompt_file, "r", encoding="utf-8") as handle:
                text = handle.read().strip()
        except OSError as exc:
            fail(f"could not read IMAGE_PROMPT_FILE ({prompt_file}): {exc}")
        if text:
            return text
    inline = os.environ.get("IMAGE_PROMPT", "").strip()
    if inline:
        return inline
    fail("no image prompt provided (set IMAGE_PROMPT_FILE or IMAGE_PROMPT)")


def _write_debug_json(path: str, payload: dict) -> None:
    """Persist a debug JSON payload (best effort, never raises)."""
    if not path:
        return
    try:
        out_dir = os.path.dirname(path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print(f"Wrote image debug trace: {path}")
    except OSError as exc:
        print(f"WARNING: could not write IMAGE_DEBUG_FILE ({path}): {exc}", file=sys.stderr)


def _env_truthy(name: str, default: bool = False) -> bool:
    """Interpret an env var as boolean (1/true/yes/on)."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _emit_image_trace(payload: dict) -> None:
    """Emit image-generation traces to stdout for Actions/Copilot UI."""
    print("::group::AI TRACE - image prompts")
    print("BASE_PROMPT:")
    print(payload.get("base_prompt", ""))
    print("\nSTYLE_SUFFIX:")
    print(payload.get("style_suffix", ""))
    print("\nFINAL_PROMPT:")
    print(payload.get("final_prompt", ""))
    print("::endgroup::")

    print("::group::AI TRACE - image summary")
    summary = {
        "deployment": payload.get("deployment"),
        "size": payload.get("size"),
        "cover_path": payload.get("cover_path"),
        "output_bytes": payload.get("output_bytes"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("::endgroup::")


def main() -> None:
    endpoint = os.environ.get("AOAI_ENDPOINT", "").strip()
    if not endpoint:
        fail("no Foundry endpoint provided (set AOAI_ENDPOINT)")

    deployment = os.environ.get("AOAI_IMAGE_DEPLOYMENT", "").strip()
    if not deployment:
        fail("no image deployment provided (set AOAI_IMAGE_DEPLOYMENT)")

    token = os.environ.get("AOAI_TOKEN", "").strip()
    if not token:
        fail("no bearer token provided (set AOAI_TOKEN; never pass it on the command line)")

    cover_path = os.environ.get("COVER_PATH", "").strip()
    if not cover_path:
        fail("no output path provided (set COVER_PATH)")

    size = os.environ.get("AOAI_IMAGE_SIZE", "1024x1024").strip() or "1024x1024"
    try:
        timeout = float(os.environ.get("AOAI_IMAGE_TIMEOUT", "300"))
    except ValueError:
        fail("AOAI_IMAGE_TIMEOUT must be a number (seconds)")

    image_debug_file = os.environ.get("IMAGE_DEBUG_FILE", "").strip()
    trace_stdout = _env_truthy("IMAGE_TRACE_STDOUT", default=False)

    base_prompt = read_prompt()
    prompt = base_prompt + COVER_STYLE_SUFFIX

    client = FoundryImageClient(
        endpoint=endpoint,
        deployment=deployment,
        token=token,
        timeout=timeout,
    )
    try:
        image_bytes = client.generate(prompt, size=size)
    except FoundryError as exc:
        # Fail closed: no PR without a valid cover. The message carries no secret
        # (only the endpoint/deployment and the API response snippet).
        fail(
            f"image generation failed. Endpoint/deployment: {endpoint} / {deployment}. {exc}"
        )

    if len(image_bytes) < 100:
        fail("the generated image was unexpectedly small; aborting")

    out_dir = os.path.dirname(cover_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(cover_path, "wb") as handle:
        handle.write(image_bytes)

    _write_debug_json(
        image_debug_file,
        {
            "endpoint": endpoint,
            "deployment": deployment,
            "size": size,
            "timeout": timeout,
            "cover_path": cover_path,
            "base_prompt": base_prompt,
            "style_suffix": COVER_STYLE_SUFFIX,
            "final_prompt": prompt,
            "output_bytes": len(image_bytes),
        },
    )
    if trace_stdout:
        _emit_image_trace(
            {
                "deployment": deployment,
                "size": size,
                "cover_path": cover_path,
                "base_prompt": base_prompt,
                "style_suffix": COVER_STYLE_SUFFIX,
                "final_prompt": prompt,
                "output_bytes": len(image_bytes),
            }
        )

    print(f"Generated cover image: {cover_path} ({len(image_bytes)} bytes)")


if __name__ == "__main__":
    main()
