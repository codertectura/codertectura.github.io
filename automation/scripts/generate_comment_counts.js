const fs = require("node:fs");
const path = require("node:path");

const repository = "codertectura/codertectura.github.io-comments";
const categoryId = "DIC_kwDOKn145M4CameH";
const pageFields = "totalCount pageInfo { hasNextPage endCursor }";
const discussionsQuery = `query Discussions($cursor: String, $categoryId: ID!) {
    category: node(id: $categoryId) { ... on DiscussionCategory { id repository { nameWithOwner } } }
    repository(owner: "codertectura", name: "codertectura.github.io-comments") {
        nameWithOwner isPrivate hasDiscussionsEnabled
        discussions(first: 100, after: $cursor, categoryId: $categoryId,
            orderBy: {field: CREATED_AT, direction: ASC}) {
            ${pageFields}
            nodes { id title category { id } }
        }
    }
}`;
const commentsQuery = `query Comments($id: ID!, $cursor: String) {
    node(id: $id) { ... on Discussion {
        id comments(first: 100, after: $cursor) {
            ${pageFields}
            nodes { id }
        }
    } }
}`;
const repliesQuery = `query Replies($id: ID!, $cursor: String) {
    node(id: $id) { ... on DiscussionComment {
        id replies(first: 100, after: $cursor) {
            ${pageFields}
            nodes { id }
        }
    } }
}`;

async function graphql(token, query, variables, fetchImpl) {
    if (!token) throw new Error("GITHUB_TOKEN is required; no snapshot was written");
    let response;
    let payload;
    try {
        response = await fetchImpl("https://api.github.com/graphql", {
            method: "POST",
            headers: {
                Authorization: `Bearer ${token}`,
                "Content-Type": "application/json",
                "User-Agent": "CODERTECTURA-comment-counts",
            },
            body: JSON.stringify({ query, variables }),
            signal: AbortSignal.timeout(30000),
        });
        if (response.ok) payload = await response.json();
    } catch {
        throw new Error("GitHub GraphQL request failed or returned invalid JSON");
    }
    if (!response.ok) throw new Error(`GitHub GraphQL HTTP ${response.status}`);
    if (!payload?.data || (payload.errors !== undefined &&
        (!Array.isArray(payload.errors) || payload.errors.length))) {
        throw new Error("GitHub GraphQL returned errors or missing data; check token access");
    }
    return payload.data;
}

async function collectPages(loadPage) {
    const nodes = [];
    const ids = new Set();
    const cursors = new Set();
    let cursor = null;
    let expected;

    do {
        const page = await loadPage(cursor);
        if (!page || !Number.isSafeInteger(page.totalCount) || page.totalCount < 0 ||
            !Array.isArray(page.nodes) || page.nodes.length > 100 ||
            typeof page.pageInfo?.hasNextPage !== "boolean") {
            throw new Error("Invalid or inaccessible GraphQL connection");
        }
        expected ??= page.totalCount;
        if (expected !== page.totalCount) throw new Error("Connection changed during capture");
        for (const node of page.nodes) {
            if (!node || typeof node.id !== "string" || !node.id || ids.has(node.id)) {
                throw new Error("Missing or duplicate GraphQL node");
            }
            ids.add(node.id);
            nodes.push(node);
        }
        if (nodes.length > expected) throw new Error("Connection exceeds totalCount");
        if (!page.pageInfo.hasNextPage) {
            if (nodes.length !== expected) throw new Error("Incomplete GraphQL pagination");
            return nodes;
        }
        cursor = page.pageInfo.endCursor;
        if (!page.nodes.length || nodes.length >= expected ||
            typeof cursor !== "string" || !cursor || cursors.has(cursor)) {
            throw new Error("GraphQL pagination did not advance");
        }
        cursors.add(cursor);
    } while (true);
}

async function generateSnapshot({ token, fetchImpl = fetch }) {
    const request = (query, variables) => graphql(token, query, variables, fetchImpl);
    const discussions = await collectPages(async (cursor) => {
        const data = await request(discussionsQuery, { cursor, categoryId });
        const source = data.repository;
        if (source?.nameWithOwner !== repository || source.isPrivate !== false ||
            source.hasDiscussionsEnabled !== true || data.category?.id !== categoryId ||
            data.category.repository?.nameWithOwner !== repository) {
            throw new Error("Public comments repository or category is unavailable");
        }
        return source.discussions;
    });
    const counts = [];
    const titles = new Set();
    for (const discussion of discussions) {
        if (typeof discussion.title !== "string" || !discussion.title ||
            titles.has(discussion.title) || discussion.category?.id !== categoryId) {
            throw new Error("Invalid or ambiguous discussion title/category");
        }
        titles.add(discussion.title);
        const comments = await collectPages(async (cursor) => {
            const data = await request(commentsQuery, { id: discussion.id, cursor });
            if (data.node?.id !== discussion.id) throw new Error("Discussion is unavailable");
            return data.node.comments;
        });
        let replyCount = 0;
        for (const comment of comments) {
            const replies = await collectPages(async (cursor) => {
                const data = await request(repliesQuery, { id: comment.id, cursor });
                if (data.node?.id !== comment.id) throw new Error("Comment is unavailable");
                return data.node.replies;
            });
            replyCount += replies.length;
        }
        const total = comments.length + replyCount;
        if (!Number.isSafeInteger(total)) throw new Error("Comment count exceeds safe integer range");
        counts.push({
            id: discussion.id,
            title: discussion.title,
            comments: comments.length,
            replies: replyCount,
            total,
        });
    }
    return {
        schemaVersion: 1,
        repository,
        categoryId,
        mapping: "og:title",
        complete: true,
        capturedAt: new Date().toISOString(),
        discussions: counts,
    };
}

async function generateFile(output, options) {
    const snapshot = await generateSnapshot(options);
    const directory = path.dirname(output);
    fs.mkdirSync(directory, { recursive: true });
    const temporary = fs.mkdtempSync(path.join(directory, ".comment-counts-"));
    try {
        const staged = path.join(temporary, "snapshot.json");
        fs.writeFileSync(staged, `${JSON.stringify(snapshot)}\n`, "utf8");
        fs.renameSync(staged, output);
    } finally {
        fs.rmSync(temporary, { recursive: true, force: true });
    }
    return snapshot;
}

if (require.main === module) {
    const output = process.argv[2] || path.join(__dirname, "..", "..", "static", "comment-counts.json");
    generateFile(output, { token: process.env.GITHUB_TOKEN }).then((snapshot) => {
        console.log(`Captured ${snapshot.discussions.length} discussions at ${snapshot.capturedAt}`);
    }).catch((error) => {
        console.error(`Comment snapshot failed: ${error.message}`);
        process.exitCode = 1;
    });
}

module.exports = { collectPages, generateSnapshot, generateFile };
