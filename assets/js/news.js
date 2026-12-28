(() => {
    const root = document.querySelector('[data-news]');

    if (!root) {
        return;
    }

    // Six rows of four cards.
    const batchSize = 24;
    // Browsers accept cookies from these image hosts, so their cards keep the generic cover.
    const cookieImageHosts = new Set(['blogs.microsoft.com', 'blogs.windows.com', 'commandline.microsoft.com']);
    const grid = root.querySelector('[data-news-grid]');
    const filters = root.querySelector('[data-news-filters]');
    const status = root.querySelector('[data-news-status]');
    const sentinel = root.querySelector('[data-news-sentinel]');
    const template = root.querySelector('[data-news-card]');
    const dateFormat = new Intl.DateTimeFormat('es-ES', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        timeZone: 'Europe/Madrid'
    });

    let items = [];
    let areas = {};
    let selection = [];
    let rendered = 0;

    // Feed data is untrusted: it only reaches the DOM through textContent and
    // attributes of elements created from the template.
    const createCard = (item) => {
        const card = template.content.firstElementChild.cloneNode(true);
        const media = card.querySelector('.post-card__media');
        const title = card.querySelector('h2 a');
        const time = card.querySelector('time');
        const terms = card.querySelector('.post-card__terms');

        media.href = item.url;
        media.setAttribute('aria-label', `Leer ${item.title} (se abre en una pestaña nueva)`);
        title.href = item.url;
        title.textContent = item.title;
        time.dateTime = item.date;
        time.textContent = dateFormat.format(new Date(item.date));
        card.querySelector('.news-card__summary').textContent = item.summary;

        const tags = item.tags.length ? item.tags : item.areas.map((area) => areas[area] || area);
        tags.slice(0, 3).forEach((tag) => {
            const label = document.createElement('span');
            label.textContent = tag;
            terms.appendChild(label);
        });

        if (item.image && !cookieImageHosts.has(new URL(item.image).hostname)) {
            const placeholder = media.firstElementChild;
            const image = document.createElement('img');
            image.className = 'post-card__image';
            image.alt = '';
            image.loading = 'lazy';
            image.referrerPolicy = 'no-referrer';
            // The source may remove or block the picture: keep the generic cover then.
            image.addEventListener('error', () => image.replaceWith(placeholder), { once: true });
            image.src = item.image;
            placeholder.replaceWith(image);
        }

        return card;
    };

    const observer = new IntersectionObserver((entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
            renderBatch();
        }
    }, { rootMargin: '800px 0px' });

    const renderBatch = () => {
        const batch = selection.slice(rendered, rendered + batchSize);
        grid.append(...batch.map(createCard));
        rendered += batch.length;

        // Observing again reports the sentinel once more if it is still in view.
        observer.unobserve(sentinel);

        if (rendered < selection.length) {
            observer.observe(sentinel);
        }
    };

    const select = (area) => {
        selection = area ? items.filter((item) => item.areas.includes(area)) : items;
        rendered = 0;
        grid.replaceChildren();
        status.textContent = `${selection.length} noticias`;
        filters.querySelectorAll('button').forEach((button) => {
            button.setAttribute('aria-pressed', String(button.dataset.area === area));
        });
        renderBatch();
    };

    const addFilter = (area, label) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'news-filter';
        button.dataset.area = area;
        button.textContent = label;
        button.addEventListener('click', () => select(area));
        filters.appendChild(button);
    };

    fetch(root.dataset.indexUrl)
        .then((response) => {
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            return response.json();
        })
        .then((data) => {
            ({ items, areas } = data);
            addFilter('', 'Todas');
            Object.entries(areas)
                .filter(([area]) => items.some((item) => item.areas.includes(area)))
                .forEach(([area, label]) => addFilter(area, label));
            select('');
        })
        .catch(() => {
            status.textContent = 'No se han podido cargar las noticias. Vuelve a intentarlo más tarde.';
        });
})();
