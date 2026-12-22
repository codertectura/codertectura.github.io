(async () => {
    const links = Array.from(document.querySelectorAll("a[data-comment-count]"));

    if (!links.length) return;

    const setCount = (link, count, state) => {
        const value = link.querySelector("[data-comment-count-value]");
        const title = link.dataset.commentTitle;

        link.dataset.commentState = state;
        value.textContent = count === null ? "-" : String(count);
        link.setAttribute(
            "aria-label",
            count === null
                ? `Recuento de comentarios no disponible: ${title}`
                : `${count} comentarios y respuestas: ${title}`
        );
    };

    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 15000);

    try {
        const response = await fetch(links[0].dataset.commentCountsUrl, {
            credentials: "omit",
            signal: controller.signal,
        });
        if (!response.ok) throw new Error("Comment counts unavailable");

        const snapshot = await response.json();
        if (snapshot?.schemaVersion !== 1 || snapshot.complete !== true ||
            snapshot.repository !== "codertectura/codertectura.github.io-comments" ||
            snapshot.categoryId !== "DIC_kwDOKn145M4CameH" || snapshot.mapping !== "og:title" ||
            typeof snapshot.capturedAt !== "string" ||
            !Number.isFinite(Date.parse(snapshot.capturedAt)) || !Array.isArray(snapshot.discussions)) {
            throw new Error("Invalid comment snapshot");
        }

        const counts = new Map();
        const ids = new Set();
        for (const discussion of snapshot.discussions) {
            if (!discussion || typeof discussion.id !== "string" || !discussion.id ||
                typeof discussion.title !== "string" || !discussion.title ||
                counts.has(discussion.title) || ids.has(discussion.id) ||
                ![discussion.comments, discussion.replies, discussion.total]
                    .every((count) => Number.isSafeInteger(count) && count >= 0) ||
                discussion.total !== discussion.comments + discussion.replies) {
                throw new Error("Invalid discussion count");
            }
            counts.set(discussion.title, discussion.total);
            ids.add(discussion.id);
        }

        // Discussion #33 predates the Markdown emphasis markers in this article title.
        const aliases = new Map([
            [
                "Framework de Programación Orientada a Aspectos (AOP) en C# - Parte 2: Registro de Eventos (*Logging*) | CODERTECTURA",
                "Framework de Programación Orientada a Aspectos (AOP) en C# - Parte 2: Registro de Eventos (Logging) | CODERTECTURA",
            ],
        ]);
        links.forEach((link) => {
            const term = link.dataset.commentTerm;
            const count = counts.get(term) ?? counts.get(aliases.get(term)) ?? 0;
            setCount(link, count, count === 0 ? "empty" : "loaded");
        });
    } catch {
        links.forEach((link) => setCount(link, null, "unavailable"));
    } finally {
        window.clearTimeout(timeoutId);
    }
})();