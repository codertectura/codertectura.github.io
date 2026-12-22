const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(
    path.join(__dirname, "..", "assets", "js", "comment-counts.js"),
    "utf8"
);

class CountLink {
    constructor(title) {
        this.dataset = {
            commentState: "pending",
            commentTerm: `${title} | CODERTECTURA`,
            commentTitle: title,
            commentCountsUrl: "/comment-counts.json",
        };
        this.count = { textContent: "" };
        this.attributes = {};
    }

    querySelector(selector) {
        assert.equal(selector, "[data-comment-count-value]");
        return this.count;
    }

    setAttribute(name, value) {
        this.attributes[name] = value;
    }
}

function snapshot(discussions = []) {
    return {
        schemaVersion: 1,
        repository: "codertectura/codertectura.github.io-comments",
        categoryId: "DIC_kwDOKn145M4CameH",
        mapping: "og:title",
        complete: true,
        capturedAt: new Date().toISOString(),
        discussions,
    };
}

async function startCounter(titles, payload = snapshot(), failure = null) {
    const links = titles.map((title) => new CountLink(title));
    const requests = [];
    const document = {
        createElement(tagName) {
            throw new Error(`Unexpected element: ${tagName}`);
        },
        querySelectorAll(selector) {
            assert.equal(selector, "a[data-comment-count]");
            return links;
        },
    };
    const window = {
        clearTimeout() { },
        setTimeout() { return 1; },
    };
    const fetch = async (url, options) => {
        requests.push({ url, options });
        if (failure === "network") throw new Error("Network unavailable");
        return {
            ok: failure !== "http", json: async () => {
                if (failure === "json") throw new SyntaxError("Invalid JSON");
                return payload;
            }
        };
    };
    await vm.runInNewContext(source, { document, window, fetch, AbortController }, {
        filename: "comment-counts.js",
    });
    return { links, requests };
}

test("a missing discussion in a complete snapshot has a count of zero", async () => {
    const { links } = await startCounter(["Missing discussion"]);

    assert.equal(links[0].dataset.commentState, "empty");
    assert.equal(links[0].count.textContent, "0");
    assert.equal(links[0].attributes["aria-label"], "0 comentarios y respuestas: Missing discussion");
});

test("discussion comments and replies are added with one request for all cards", async () => {
    const { links, requests } = await startCounter(["Active discussion", "Missing discussion"], snapshot([
        { id: "D_active", title: "Active discussion | CODERTECTURA", comments: 4, replies: 3, total: 7 },
    ]));

    assert.equal(links[0].dataset.commentState, "loaded");
    assert.equal(links[0].count.textContent, "7");
    assert.equal(links[1].count.textContent, "0");
    assert.equal(requests.length, 1);
    assert.equal(requests[0].url, "/comment-counts.json");
    assert.equal(requests[0].options.credentials, "omit");
});

test("the AOP Parte 2 legacy title resolves to discussion 33 without changing exact matches", async () => {
    const articleTitle = "Framework de Programación Orientada a Aspectos (AOP) en C# - Parte 2: Registro de Eventos (*Logging*)";
    const discussionTitle = "Framework de Programación Orientada a Aspectos (AOP) en C# - Parte 2: Registro de Eventos (Logging) | CODERTECTURA";
    const { links } = await startCounter([articleTitle, "Active discussion"], snapshot([
        { id: "D_33", title: discussionTitle, comments: 8, replies: 0, total: 8 },
        { id: "D_exact", title: "Active discussion | CODERTECTURA", comments: 2, replies: 1, total: 3 },
    ]));

    assert.equal(links[0].dataset.commentState, "loaded");
    assert.equal(links[0].count.textContent, "8");
    assert.equal(links[1].count.textContent, "3");
});

for (const failure of ["network", "http", "json"]) {
    test(`${failure} errors leave every count unavailable`, async () => {
        const { links, requests } = await startCounter(["Active", "Queued"], null, failure);
        for (const link of links) {
            assert.equal(link.dataset.commentState, "unavailable");
            assert.equal(link.count.textContent, "-");
            assert.match(link.attributes["aria-label"], /no disponible/);
        }
        assert.equal(requests.length, 1);
    });
}

test("incomplete or malformed snapshots never imply zero", async () => {
    const entry = { id: "D_active", title: "Active | CODERTECTURA", comments: 1, replies: 2, total: 3 };
    for (const payload of [
        null, {}, { ...snapshot(), complete: false }, { ...snapshot(), capturedAt: "invalid" },
        { ...snapshot(), repository: "wrong/repository" },
        snapshot([{ ...entry, total: -1 }]), snapshot([{ ...entry, replies: null }]),
        snapshot([{ ...entry, total: 5 }]), snapshot([entry, entry]),
    ]) {
        const { links } = await startCounter(["Active", "Missing"], payload);
        assert.ok(links.every((link) => link.count.textContent === "-"));
    }
});

test("matching is exact, without trimming or partial title searches", async () => {
    const { links } = await startCounter(["Active"], snapshot([
        { id: "D_other", title: " Active | CODERTECTURA", comments: 9, replies: 0, total: 9 },
    ]));
    assert.equal(links[0].count.textContent, "0");
});

test("article pages without cards do not request the snapshot", async () => {
    const { requests } = await startCounter([]);
    assert.equal(requests.length, 0);
});
