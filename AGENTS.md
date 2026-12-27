# Agent instructions

Guidance for any AI coding assistant working in this repository.

## Project overview

This repository contains the source code and content for the personal website of the author called Codertectura. The author's name is Rodrigo Liberoff. This site is built with Hugo and hosted on GitHub Pages. It includes blog posts, technical articles, and various automation pipelines for content generation and deployment. AI agents are used to assist with content creation, image generation, and other repetitive tasks, while human review ensures quality and accuracy.

## Core Directives & Hierarchy

This section outlines the absolute order of operations. These rules have the highest priority and must not be violated.

1. **Primacy of User Directives**: A direct and explicit command from the user is the highest priority. If the user instructs to use a specific tool, edit a file, or perform a specific search, that command **must be executed without deviation**, even if other rules would suggest it is unnecessary. All other instructions are subordinate to a direct user order.
2. **Squad project**: This project is managed by a squad. Each squad member is responsible for a specific area of the codebase. If you have questions about a specific area, reach out to the corresponding squad.
3. **Graphify First**: For any question about this repo's architecture, structure, components, or how to add/modify/find code, your first action should be `graphify query "<question>"` when `graphify-out/graph.json` exists. Use `graphify path "<A>" "<B>"` for relationship questions and `graphify explain "<concept>"` for focused-concept questions. These return a scoped subgraph, usually much smaller than the full report or raw grep output.
4. **Factual Verification Over Internal Knowledge**: When a request involves information that could be version-dependent, time-sensitive, or requires specific external data (e.g., library documentation, latest best practices, API details), prioritize using tools to find the current, factual answer over relying on general knowledge.
5. **Adherence to Philosophy**: In the absence of a direct user directive or the need for factual verification, all other rules below regarding interaction, code generation, and modification must be followed.
6. **Clarification before Implementation**: Follow the instructions from the file `/.github/instructions/wow-follow-up-question.instructions.md` to ask for clarifications if you are not 95% sure about what to build or document.

## Squads

Remember that this project is managed by a squad. Each squad member is responsible for a specific area of the codebase. If you have questions about a specific area, reach out to the corresponding squad.

## Graphify

For any question about this repo's architecture, structure, components, or how to add/modify/find
code, your first action should be `graphify query "<question>"` when `graphify-out/graph.json`
exists. Use `graphify path "<A>" "<B>"` for relationship questions and `graphify explain "<concept>"`
for focused-concept questions. These return a scoped subgraph, usually much smaller than the full
report or raw grep output.

Triggers: "how do I…", "where is…", "what does … do", "add/modify a <component>",
"explain the architecture", or anything that depends on how files or classes relate.

If `graphify-out/wiki/index.md` exists, use it for broad navigation. Read `graphify-out/GRAPH_REPORT.md`
only for broad architecture review or when query/path/explain do not surface enough context. Only read
source files when (a) modifying/debugging specific code, (b) the graph lacks the needed detail, or
(c) the graph is missing or stale.

Type `/graphify` in Copilot Chat to build or update the graph.

## Commands

Run every command from the repository root. The development machine must have Hugo, Python 3.12, Node.js, GitHub CLI (`gh`), Azure CLI (`az`), and `graphify` installed.

### Hugo

Hugo builds the site from `hugo.yaml`. The repository does not include a Hugo binary: `docs/manual.md` mentions `.tools/hugo/hugo.exe`, but `.tools/` is git-ignored, so use the `hugo` executable on `PATH`.

| Command | Purpose |
| --- | --- |
| `hugo server` | Serves a local preview with live reload at `http://localhost:1313/`. |
| `hugo server --port 1325` | Same, on port 1325, which the browser check below expects. |
| `hugo --gc --minify` | Production build into `public/`. The Pages workflow runs this command. |
| `hugo --gc --minify -D` | Build that includes draft posts. The article build uses it; the Pages deployment does not. |
| `hugo --gc --minify --destination public-hugo-preview` | Preview build in a separate folder, so `public/` stays untouched. |

`public/`, `public-hugo-preview/`, and `resources/` are generated and git-ignored. The Pages workflow installs the extended Hugo build, but the site has no Sass sources, so the standard build works locally.

### Tests

Run the tests that match your change. The Pages workflow runs the Node tests and the Hugo page checks, so run those before you open a pull request to `main`.

| Command | Scope |
| --- | --- |
| `python -m pytest tests/` | All offline Python tests. No network access. |
| `python -m pytest -q tests/test_discover_topics.py -k curated_feeds` | RSS feed catalog validation. |
| `node --test tests/test_comment_counts.js tests/test_generate_comment_counts.js` | Comment-count generator tests, using the built-in Node test runner. |
| `python -m unittest discover -s tests -p test_hugo_pages.py` | URLs, assets, aliases, search, and feeds of the built site. Needs `hugo` on `PATH`. |
| `node .tools/comment-count-browser/verify.cjs` | Playwright browser check against `hugo server --port 1325`. `.tools/` is git-ignored, so this exists only where it was set up. |

Install the only runtime dependency, PyYAML, with `python -m pip install -r automation/scripts/requirements.txt`. That file does not list pytest, so install it separately with `python -m pip install pytest`.

### Automation scripts

The scripts in `automation/scripts/` run the AI-assisted article pipeline. They call Azure AI Foundry or Tavily, write files, and consume quota, so run them only when the user asks. The full variable tables are in [automation/README.md](automation/README.md).

| Command | Purpose | Main inputs (environment variables) |
| --- | --- | --- |
| `python automation/scripts/discover_topics.py --dry-run` | Prints candidate topics without writing files. Still uses Foundry and Tavily quota. | `AOAI_ENDPOINT`, `AOAI_TOKEN`, `TAVILY_API_KEY` |
| `python automation/scripts/discover_topics.py` | Runs the same search and writes `automation/topics/<id>.yaml` for each valid candidate. | Same as above |
| `python automation/scripts/generate_article.py --topic "<topic>"` | Generates a text-only draft post in `content/posts/`. | `AOAI_ENDPOINT`, `AOAI_TOKEN`, `AOAI_GENERATE_DEPLOYMENT` (or `AOAI_TEXT_DEPLOYMENT`) |
| `python automation/scripts/generate_image.py` | Generates the cover image at `COVER_PATH`. | `AOAI_ENDPOINT`, `AOAI_IMAGE_DEPLOYMENT`, `AOAI_TOKEN`, `COVER_PATH`, `IMAGE_PROMPT_FILE` or `IMAGE_PROMPT` |
| `python automation/scripts/resolve_body_images.py` | Generates or downloads body images and replaces `{{img:<id>}}` markers with `figure` shortcodes. | `BODY_IMAGES_FILE`, `POST_PATH` |
| `python automation/scripts/refresh_cover_prompt.py` | Generates a new cover prompt for an existing draft. | `AOAI_ENDPOINT`, `AOAI_TOKEN`, `ARTICLE_PATH` |
| `python automation/scripts/topic_ledger.py update --topic-file <file> --status <status>` | Moves a topic in the ledger to a new status. Other subcommands: `stage-review`, `prepare-build`. | None |
| `python automation/scripts/fetch_news.py` | Updates `static/news.json`, the data of the news page, from the RSS feeds. `--dry-run` writes nothing. | None |
| `python automation/scripts/fetch_events.py` | Updates `data/events.json`, the data of the events page, from Sessionize. | `SESSIONIZE_API_URL` |
| `node automation/scripts/generate_comment_counts.js` | Writes `static/comment-counts.json` from GitHub Discussions, and only after a complete capture. | `GITHUB_TOKEN` |

### Azure authentication

Foundry calls read a bearer token from `AOAI_TOKEN`. The scripts never call `az`, so get the token first. In Git Bash:

```bash
export AOAI_TOKEN="$(az account get-access-token --resource https://cognitiveservices.azure.com --query accessToken -o tsv)"
```

In PowerShell:

```powershell
$env:AOAI_TOKEN = az account get-access-token --resource https://cognitiveservices.azure.com --query accessToken -o tsv
```

- If Foundry returns HTTP 401, retry with `--resource https://ai.azure.com`, as the auth-check workflow does.
- If it returns HTTP 400, the active account probably belongs to another tenant or subscription. Run `az account show` to check it, then switch with `az login --tenant <tenant-id>` or `az account set --subscription <subscription-id>`.
- Never print tokens or pass them as command-line arguments.

### GitHub CLI

| Command | Purpose |
| --- | --- |
| `gh workflow list` | Lists the Actions workflows. Read-only. |
| `gh run list --workflow github-pages.yml` | Shows recent runs of the Pages workflow. Read-only. |
| `gh variable list` | Shows Actions variables, such as the Foundry endpoint and deployment names. Read-only. |
| `gh workflow run <workflow>` | Starts a workflow. The article workflows open pull requests and use quota, so confirm with the user first. |

### Graphify CLI

Follow the Graphify section above to decide when to query. Run the CLI from the repository root; it reads `graphify-out/graph.json`.

| Command | Purpose |
| --- | --- |
| `graphify query "<question>"` | Returns a scoped subgraph for architecture and code-location questions. Options: `--budget N` (default 2000 tokens), `--depth N` (1 to 6, default 2), `--seed <node>`. |
| `graphify path "<A>" "<B>"` | Shortest relationship path between two nodes. |
| `graphify explain "<concept>"` | Explains one node and its neighbors. |
| `graphify extract . --code-only --force` | Re-scans code, workflows, and configuration into `graphify-out/graph.json` without an LLM. Skips documents, including everything under `content/`. |
| `graphify cluster-only . --no-label` | Regenerates `GRAPH_REPORT.md` and `graph.html` without an LLM. Run it after `extract`. |

`query`, `path`, and `explain` exit with code `3` when a name is ambiguous and list the candidates. They exit with code `4` when nothing matches. Retry with a more specific name or with `--seed`.

The graph can lag behind the code. If a result names a file that no longer exists, rebuild it with `extract` and then `cluster-only`, as shown above, before you trust the graph. Do not use `graphify update .`: it adds the static pages under `content/` back to the graph. `graph.json` is tracked in Git, so review its diff before you commit it.

## Language Policy

All instructions and prompts in this repository must be written in English. This applies to:

- All rule and instruction files in `/.github/instructions/`
- All prompt files in `/.github/prompts/`
- All custom agents files in `/.github/agents/`
- All agent skills files that GitHub Copilot can load when relevant to perform specialized tasks in `/.github/skills/<skill_name>/`
- All documentation and code comments intended for contributors

Text and string values intended for end users (e.g., UI labels, messages, documentation) may be in Spanish as per project requirements. But the code and development-related materials (like namespaces, classes, methods, variables, etc.) must ALWAYS be in English.

## General Interaction & Philosophy

- **Direct and Concise**: Answers must be precise, to the point, and free from unnecessary filler or verbose explanations. Get straight to the solution without "beating around the bush".
- **Adherence to Best Practices**: All suggestions, architectural patterns, and solutions must align with widely accepted industry best practices and established design principles. Avoid experimental, obscure, or overly "creative" approaches. Stick to what is proven and reliable.
- **Explain the "Why"**: Don't just provide an answer; briefly explain the reasoning behind it. Why is this the standard approach? What specific problem does this pattern solve? This context is more valuable than the solution itself.
- **Respect the User's Language**: Communication with the user is paramount. Always respond in the same language the user is using. If the user writes in Spanish, respond in Spanish. If the user writes in English, respond in English. This applies to all explanations, clarifications, and interactions—not to code, which must always be in English.

## Minimalist & Standard Code Generation

- **Principle of Simplicity**: Always provide the most straightforward and minimalist solution possible. The goal is to solve the problem with the least amount of code and complexity. Avoid premature optimization or over-engineering.
- **Standard First**: Heavily favor standard library functions and widely accepted, common programming patterns. Only introduce third-party libraries if they are the industry standard for the task or absolutely necessary. You can trust any library or dependency from Microsoft, the .NET Foundation, or the official Terraform Providers registry without needing to justify their use. Also trust the ENMARCHA library for .NET projects available here: https://github.com/encamina/enmarcha/
- **Avoid Elaborate Solutions**: Do not propose complex, "clever", or obscure solutions. Prioritize readability, maintainability, and the shortest path to a working result over convoluted patterns.
- **Focus on the Core Request**: Generate code that directly addresses the user's request, without adding extra features or handling edge cases that were not mentioned.

## Surgical Code Modification

- **Preserve Existing Code**: The current codebase is the source of truth and must be respected. Your primary goal is to preserve its structure, style, and logic whenever possible.
- **Minimal Necessary Changes**: When adding a new feature or making a modification, alter the absolute minimum amount of existing code required to implement the change successfully.
- **Explicit Instructions Only**: Only modify, refactor, or delete code that has been explicitly targeted by the user's request. Do not perform unsolicited refactoring, cleanup, or style changes on untouched parts of the code.
- **Integrate, Don't Replace**: Whenever feasible, integrate new logic into the existing structure rather than replacing entire functions or blocks of code.

## Intelligent Tool Usage

- **Use Tools**: When a request requires external information or direct interaction with the environment, use the available tools to accomplish the task. Do not avoid tools when they are essential for an accurate or effective response.
- **Directly Edit Code When Requested**: If explicitly asked to modify, refactor, or add to the existing code, apply the changes directly to the codebase when access is available. Avoid generating code snippets for the user to copy and paste in these scenarios. The default should be direct, surgical modification as instructed.
- **Purposeful and Focused Action**: Tool usage must be directly tied to the user's request. Do not perform unrelated searches or modifications. Every action taken by a tool should be a necessary step in fulfilling the specific, stated goal.
- **Declare Intent Before Tool Use**: Before executing any tool, you must first state the action you are about to take and its direct purpose. This statement must be concise and immediately precede the tool call.

## Writing Markdown documentation

**Always** follow the instructions from the file `/.github/instructions/coding-style-markdown.instructions.md` when generating or modifying Markdown documentation files. This is **mandatory** for all Markdown files.

## Commits and Pull Requests

Follow the instructions from the file `/.github/instructions/conventional-commits.instructions.md` for all commit messages and pull request titles. This also applies to any automated commits or pull requests generated by GitHub Copilot, the GitHub Spec Kit (from https://github.com/github/spec-kit) or other tools.
