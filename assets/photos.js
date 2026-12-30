// Filters the photo gallery by subject and decade. The photos themselves are written into the
// page by tools/photos.py, so without this script they are simply all shown.
(() => {
    const NAMES = { farms: 'Farms', people: 'People', town: 'Town', river: 'River', land: 'Land', churches: 'Churches', wildlife: 'Wildlife' };

    function initPhotos() {
        const filter = document.getElementById('photo-filter');
        if (!filter || !filter.hidden) return;

        const gallery = document.querySelector('.photos');
        const photos = Array.from(gallery.querySelectorAll('.photo'), el => ({
            el,
            tags: el.dataset.tags.split(' ').filter(Boolean),
            decade: el.dataset.year ? `${el.dataset.year.slice(0, 3)}0s` : 'Undated',
        }));
        if (!photos.length) return;

        // One slider stop per decade that has photos, oldest first, with undated ones last
        const decades = [...new Set(photos.map(p => p.decade))].sort();
        const stops = ['All years', ...decades];
        const slider = document.getElementById('photo-year');
        const bars = filter.querySelector('.year-bars');
        const tagBox = filter.querySelector('.photo-tags');
        const count = document.getElementById('photo-count');
        let tag = '';

        slider.max = stops.length - 1;
        stops.forEach((name, i) => {
            const bar = document.createElement('div');
            bar.className = 'year-bar';
            bar.style.setProperty('--at', i / Math.max(1, stops.length - 1));
            bar.innerHTML = `<i></i><span>${i ? name : 'All'}</span>`;
            bar.addEventListener('click', () => { slider.value = i; update(); });
            bars.appendChild(bar);
        });
        const used = Object.keys(NAMES).filter(t => photos.some(p => p.tags.includes(t)));
        ['', ...used].forEach(name => {
            const button = document.createElement('button');
            button.type = 'button';
            button.dataset.tag = name;
            button.addEventListener('click', () => { tag = name; update(); });
            tagBox.appendChild(button);
        });

        function update() {
            const stop = stops[slider.value];
            const inYears = (p, s) => s === 'All years' || p.decade === s;
            const inTag = (p, t) => !t || p.tags.includes(t);
            const shown = photos.filter(p => {
                const match = inYears(p, stop) && inTag(p, tag);
                p.el.hidden = !match;
                return match;
            });

            // Each control shows what it would give alongside the other one
            tagBox.querySelectorAll('button').forEach(button => {
                const total = photos.filter(p => inYears(p, stop) && inTag(p, button.dataset.tag)).length;
                button.textContent = `${NAMES[button.dataset.tag] || 'All'} ${total}`;
                button.setAttribute('aria-pressed', String(button.dataset.tag === tag));
                button.disabled = total === 0 && button.dataset.tag !== tag;
            });
            const totals = decades.map(d => photos.filter(p => p.decade === d && inTag(p, tag)).length);
            const most = Math.max(...totals, 1);
            bars.querySelectorAll('.year-bar').forEach((bar, i) => {
                bar.firstChild.style.height = i ? `${(totals[i - 1] / most) * 100}%` : '0';
                bar.classList.toggle('on', i === Number(slider.value) || (slider.value === '0' && i > 0));
            });

            const kind = tag ? ` tagged ${NAMES[tag].toLowerCase()}` : '';
            const when = stop === 'All years' ? '' : stop === 'Undated' ? ' with no date' : ` from the ${stop}`;
            count.textContent = `${shown.length || 'No'} ${shown.length === 1 ? 'photo' : 'photos'}${kind}${when}`;
            slider.setAttribute('aria-valuetext', stop);
            gallery.scrollLeft = 0;
        }

        slider.addEventListener('input', update);
        filter.hidden = false;
        update();
    }

    // photos.html has the gallery from the start; index.html gets it once loader.js is done.
    document.addEventListener('DOMContentLoaded', initPhotos);
    document.addEventListener('SectionsLoaded', initPhotos);
})();
