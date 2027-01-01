// One player for the council meeting videos. Nothing plays until someone presses play. When a
// video ends, the next one in the list follows. Without this script the list items are plain links.
document.addEventListener('DOMContentLoaded', () => {
    const player = document.getElementById('meeting-video');
    const items = Array.from(document.querySelectorAll('.video-item'));
    if (!player || !items.length) return;
    let current = 0;

    // Keep the list short until someone asks for all of it, or the queue reaches a hidden video
    const SHOWN = 6;
    const extra = items.slice(SHOWN).map(item => item.closest('li'));
    const more = document.createElement('button');
    function showAll() {
        extra.forEach(li => { li.hidden = false; });
        more.remove();
    }
    if (extra.length) {
        extra.forEach(li => { li.hidden = true; });
        more.type = 'button';
        more.className = 'video-more';
        more.textContent = `Show all ${items.length} videos`;
        more.addEventListener('click', () => {
            showAll();
            items[SHOWN].focus();
        });
        document.querySelector('.video-list').after(more);
    }

    function mark() {
        items.forEach((item, i) => {
            item.classList.toggle('current', i === current);
            if (i === current) item.setAttribute('aria-current', 'true');
            else item.removeAttribute('aria-current');
        });
    }

    function show(index) {
        const item = items[index];
        current = index;
        if (extra.length && index >= SHOWN) showAll();
        mark();
        player.querySelectorAll('track').forEach(track => track.remove());
        player.poster = item.dataset.poster;
        player.src = item.getAttribute('href');
        if (item.dataset.captions) {
            const track = document.createElement('track');
            Object.assign(track, { kind: 'captions', srclang: 'en', label: 'English', src: item.dataset.captions });
            player.appendChild(track);
        }
        // Only reached after a click or when a video the visitor started has ended
        player.play().catch(() => {});
    }

    items.forEach((item, i) => item.addEventListener('click', event => {
        event.preventDefault();
        if (i === current) player.play().catch(() => {});
        else show(i);
        player.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }));
    player.addEventListener('ended', () => {
        if (current + 1 < items.length) show(current + 1);
    });
    mark();
});
