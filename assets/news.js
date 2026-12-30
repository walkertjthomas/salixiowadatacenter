// Filters the headline cards already in the page. The cards themselves are written by
// tools/update.py, so there is nothing to fetch and nothing to fail for visitors.
(() => {
    const VISIBLE = 6;

    function initNews() {
        const feed = document.getElementById('live-news-feed');
        if (!feed || feed.dataset.ready) return;
        feed.dataset.ready = 'true';

        const input = document.getElementById('news-search');
        const toggle = document.getElementById('news-toggle');
        const empty = document.getElementById('news-empty');
        const cards = Array.from(feed.querySelectorAll('.news-card'));
        let showAll = false;

        function update() {
            const terms = input.value.toLowerCase().split(/\s+/).filter(Boolean);
            let matches = 0;
            cards.forEach((card, i) => {
                const text = card.textContent.toLowerCase();
                const match = terms.every(term => text.includes(term));
                if (match) matches++;
                card.hidden = !match || (!terms.length && !showAll && i >= VISIBLE);
            });
            empty.hidden = matches > 0;
            toggle.hidden = terms.length > 0 || cards.length <= VISIBLE;
            toggle.textContent = showAll ? 'Show fewer' : `Show all ${cards.length}`;
            toggle.setAttribute('aria-expanded', String(showAll));
        }

        input.addEventListener('input', update);
        toggle.addEventListener('click', () => {
            showAll = !showAll;
            update();
        });
        update();
    }

    // news.html has the cards from the start; index.html gets them once loader.js is done.
    document.addEventListener('DOMContentLoaded', initNews);
    document.addEventListener('SectionsLoaded', initNews);
})();
