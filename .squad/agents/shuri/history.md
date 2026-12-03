# Shuri History

## Seed Context — 2026-06-10

- Project: CODERTECTURA-Blog.
- Owner: Rodrigo Liberoff.
- Goal: migrate from current static/Jekyll-style structure to Hugo.
- Must preserve existing Markdown posts and images.
- Need to maintain image references, slugs, categories, and publication dates where possible.


## 2026-08-21 — Editorial review of AI posts for code quality (read-only)

Reviewed recent AI-generated posts for hands-on code value per Rodrigo's directive. Verdicts: azure-linux-wsl = decorative code; gpt-5.6 = business/no-code (correctly exempt); foundry-observability = minimal hands-on. Produced a 9-point hands-on checklist and a walkthrough article structure proposal — reuse these when the enforcement work starts (see decisions.md 2026-08-21 entry; implementation pending). Also flagged the 2026-07-28 post (`draft:false` + `review_status:pending`) as a possible two-lock violation — handed to Natasha.

## 2026-11-02 - Cosmos DB/Aspire draft handoff

Authored Rodrigo Liberoff's sequel with eight references, Sergio Parra Guerra credit, first-part relref, and eight snippets matching Bruce's validated sample. Natasha approved; removed only the duplicate body H1 afterward. The immediate temporary Hugo draft/future build passed with one rendered H1, resolving relref, and clean diagnostics. Keep `draft:true`, `assisted:true`, and human review pending. The first part remains unchanged; do not describe Docker-backed CRUD, TLS, or ETags as runtime-tested.
