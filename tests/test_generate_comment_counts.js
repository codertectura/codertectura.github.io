const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const { collectPages, generateSnapshot, generateFile } = require("../automation/scripts/generate_comment_counts.js");

const categoryId = "DIC_kwDOKn145M4CameH";
const discussion = { id: "D_article", title: "Article | CODERTECTURA", category: { id: categoryId } };
const page = (nodes, totalCount = nodes.length, next = null) => ({
    nodes, totalCount, pageInfo: { hasNextPage: next !== null, endCursor: next },
});
const repositoryData = (connection) => ({
    category: { id: categoryId, repository: { nameWithOwner: "codertectura/codertectura.github.io-comments" } },
    repository: {
        nameWithOwner: "codertectura/codertectura.github.io-comments",
        isPrivate: false,
        hasDiscussionsEnabled: true,
        discussions: connection,
    },
});

function api(responses) {
    const calls = [];
    return {
        calls,
        token: "authenticated-test-credential",
        fetchImpl: async (url, options) => {
            assert.equal(url, "https://api.github.com/graphql");
            assert.equal(options.headers.Authorization, "Bearer authenticated-test-credential");
            calls.push(JSON.parse(options.body));
            assert.ok(responses.length, "Unexpected API request");
            const payload = responses.shift();
            if (payload instanceof Error) throw payload;
            return { ok: true, json: async () => payload };
        },
    };
}

test("an accessible empty category produces a complete empty snapshot with a real capture time", async () => {
    const started = Date.now();
    const snapshot = await generateSnapshot(api([{ data: repositoryData(page([])) }]));
    assert.deepEqual(snapshot.discussions, []);
    assert.equal(snapshot.complete, true);
    assert.equal(snapshot.schemaVersion, 1);
    assert.equal(snapshot.mapping, "og:title");
    assert.ok(Date.parse(snapshot.capturedAt) >= started);
    assert.ok(Date.parse(snapshot.capturedAt) <= Date.now());
});

test("discussions, comments and replies are paginated independently and summed", async () => {
    const options = api([
        { data: repositoryData(page([discussion], 2, "discussion-next")) },
        { data: repositoryData(page([{ ...discussion, id: "D_empty", title: "Empty | CODERTECTURA" }], 2)) },
        { data: { node: { id: discussion.id, comments: page([{ id: "C_first" }], 2, "comment-next") } } },
        { data: { node: { id: discussion.id, comments: page([{ id: "C_second" }], 2) } } },
        { data: { node: { id: "C_first", replies: page([{ id: "R_first" }], 2, "reply-next") } } },
        { data: { node: { id: "C_first", replies: page([{ id: "R_second" }], 2) } } },
        { data: { node: { id: "C_second", replies: page([]) } } },
        { data: { node: { id: "D_empty", comments: page([]) } } },
    ]);
    const snapshot = await generateSnapshot(options);
    assert.deepEqual(snapshot.discussions, [
        { id: discussion.id, title: discussion.title, comments: 2, replies: 2, total: 4 },
        { id: "D_empty", title: "Empty | CODERTECTURA", comments: 0, replies: 0, total: 0 },
    ]);
    assert.deepEqual(options.calls.map((call) => call.variables.cursor), [
        null, "discussion-next", null, "comment-next", null, "reply-next", null, null,
    ]);
    assert.match(options.calls[0].query, /orderBy: \{field: CREATED_AT, direction: ASC\}/);
    assert.match(options.calls[2].query, /comments\(first: 100, after: \$cursor\)/);
    assert.match(options.calls[4].query, /replies\(first: 100, after: \$cursor\)/);
});

test("pagination counts beyond the first 100 replies", async () => {
    const nodes = Array.from({ length: 101 }, (_, index) => ({ id: `R_${index}` }));
    const cursors = [];
    const result = await collectPages(async (cursor) => {
        cursors.push(cursor);
        return cursor ? page(nodes.slice(100), 101) : page(nodes.slice(0, 100), 101, "next");
    });
    assert.equal(result.length, 101);
    assert.deepEqual(cursors, [null, "next"]);
});

test("truncated, changing, null, duplicate and stalled connections fail closed", async () => {
    for (const pages of [
        [null], [page([], 1)], [page([null])], [page([{ id: "C" }, { id: "C" }])],
        [page([{ id: "C" }], 2, "")], [page([], 1, "next")],
        [{ ...page([]), pageInfo: {} }], [page([], -1)],
        [page([{ id: "C" }], 3, "same"), page([{ id: "D" }], 3, "same")],
        [page([{ id: "C" }], 2, "next"), page([{ id: "D" }], 3)],
    ]) {
        await assert.rejects(collectPages(async () => pages.shift()));
    }
});

test("API and permission failures never write or replace a snapshot", async (context) => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "comment-counts-test-"));
    context.after(() => fs.rmSync(directory, { recursive: true, force: true }));
    const output = path.join(directory, "comment-counts.json");
    const previous = '{"previous":"published snapshot"}\n';
    const failures = [
        () => api([new Error("network")]),
        () => api([{ errors: [{ message: "FORBIDDEN" }], data: repositoryData(page([])) }]),
        () => api([{ data: { repository: null } }]),
        () => api([{ data: repositoryData(page([], 1)) }]),
        () => api([{ data: { repository: { ...repositoryData(page([])).repository, isPrivate: true } } }]),
        () => api([{ data: { ...repositoryData(page([])), category: null } }]),
        () => api([{ data: { ...repositoryData(page([])), category: { id: categoryId, repository: { nameWithOwner: "other/repository" } } } }]),
        () => api([{ data: repositoryData(page([discussion])) }, { data: { node: null } }]),
        () => api([
            { data: repositoryData(page([discussion])) },
            { data: { node: { id: discussion.id, comments: page([{ id: "C" }]) } } },
            { data: { node: { id: "C", replies: page([], 1) } } },
        ]),
        () => api([{ data: repositoryData(page([discussion, { ...discussion, id: "D_duplicate" }])) },
        { data: { node: { id: discussion.id, comments: page([]) } } }]),
        () => ({ token: "credential", fetchImpl: async () => ({ ok: false, status: 403 }) }),
        () => ({ token: "credential", fetchImpl: async () => ({ ok: false, status: 429 }) }),
        () => ({ token: "credential", fetchImpl: async () => ({ ok: false, status: 500 }) }),
        () => ({ token: "credential", fetchImpl: async () => ({ ok: true, json: async () => { throw new SyntaxError(); } }) }),
        () => ({ token: "" }),
    ];
    for (const failure of failures) {
        await assert.rejects(generateFile(output, failure()));
        assert.equal(fs.existsSync(output), false);
        fs.writeFileSync(output, previous);
        await assert.rejects(generateFile(output, failure()));
        assert.equal(fs.readFileSync(output, "utf8"), previous);
        assert.deepEqual(fs.readdirSync(directory), ["comment-counts.json"]);
        fs.unlinkSync(output);
    }
});

test("successful capture replaces the output only with complete JSON and removes temporary files", async (context) => {
    const directory = fs.mkdtempSync(path.join(os.tmpdir(), "comment-counts-test-"));
    context.after(() => fs.rmSync(directory, { recursive: true, force: true }));
    const output = path.join(directory, "comment-counts.json");
    fs.writeFileSync(output, "previous snapshot");
    const result = await generateFile(output, api([{ data: repositoryData(page([])) }]));
    assert.deepEqual(JSON.parse(fs.readFileSync(output, "utf8")), result);
    assert.deepEqual(fs.readdirSync(directory), ["comment-counts.json"]);
});

test("generated snapshot fields match the full documented schema", async () => {
    const schema = JSON.parse(fs.readFileSync(path.join(__dirname, "../automation/comment-counts.schema.json"), "utf8"));
    const snapshot = await generateSnapshot(api([
        { data: repositoryData(page([discussion])) },
        { data: { node: { id: discussion.id, comments: page([]) } } },
    ]));
    assert.deepEqual(Object.keys(snapshot).sort(), schema.required.toSorted());
    for (const [name, definition] of Object.entries(schema.properties)) {
        if ("const" in definition) assert.equal(snapshot[name], definition.const);
    }
    assert.match(snapshot.capturedAt, new RegExp(schema.properties.capturedAt.pattern));
    assert.deepEqual(Object.keys(snapshot.discussions[0]).sort(), schema.properties.discussions.items.required.toSorted());
});

function verifyWorkflow(source) {
    assert.match(source, /cron: (['"])17 \*\/4 \* \* \*\1/);
    assert.match(source, /^concurrency:\r?\n  group: github-pages-\$\{\{ github\.ref \}\}\r?\n  cancel-in-progress: false\r?\n/m);
    assert.match(source, /discussions: read/);
    assert.match(source, /GITHUB_TOKEN: \$\{\{ secrets.GITHUB_TOKEN \}\}/);
    assert.doesNotMatch(source, /continue-on-error:|always\(\)|secrets\.(?!GITHUB_TOKEN)[A-Z_]+/);
    const generate = source.indexOf("run: node automation/scripts/generate_comment_counts.js");
    const build = source.indexOf("run: hugo --gc --minify");
    const upload = source.indexOf("uses: actions/upload-pages-artifact@");
    assert.ok(generate >= 0 && generate < build && build < upload);
    assert.match(source, /needs: build/);
}

test("Pages requires successful capture before build/upload/deploy with no optional secret", () => {
    const workflow = fs.readFileSync(path.join(__dirname, "../.github/workflows/github-pages.yml"), "utf8");
    verifyWorkflow(workflow);
    verifyWorkflow(workflow.replace('"17 */4 * * *"', "'17 */4 * * *'"));
    assert.throws(() => verifyWorkflow(workflow.replace("17 */4 * * *", "18 */4 * * *")));
    assert.throws(() => verifyWorkflow(workflow.replace(
        "run: node automation/scripts/generate_comment_counts.js", "run: echo skipped"
    )));
    assert.throws(() => verifyWorkflow(workflow.replace(
        "timeout-minutes: 10", "continue-on-error: true"
    )));
});
