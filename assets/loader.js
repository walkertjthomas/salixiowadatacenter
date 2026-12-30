document.addEventListener("DOMContentLoaded", async () => {
    const sections = document.querySelectorAll("section[data-src]");

    // Fetch and parse each page once, even when several sections use it
    const pages = {};
    const getPage = (src) => pages[src] ??= fetch(src).then(async (res) => {
        if (!res.ok) throw new Error(`${src} answered ${res.status}`);
        return new DOMParser().parseFromString(await res.text(), "text/html");
    });
    
    const loadPromises = Array.from(sections).map(async (section) => {
        try {
            const doc = await getPage(section.dataset.src);
            // data-part picks one element of the page; otherwise use everything in <main>
            const content = doc.querySelector(section.dataset.part ? `#${section.dataset.part}` : "main.content");
            if (content) {
                section.innerHTML = content.innerHTML;
            }
        } catch (err) {
            console.error(`Failed to load ${section.id}:`, err);
        }
    });

    await Promise.all(loadPromises);

    // Fire the event so news.js can set up the headline filter
    document.dispatchEvent(new Event("SectionsLoaded"));
});
