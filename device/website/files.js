const empty = el('div', null, 'cs-empty');
const message = el('strong');
empty.append(message);
const reset = button(empty, 'Clear filters', () => {
    $('search').value = '';
    favoriteOnly = false;
    render();
    $('search').focus();
});
$('status').setAttribute('role', 'status');
$('search').type = 'search';
$('search').setAttribute('aria-label', 'Filter this folder');
$('search').placeholder = 'Filter this folder';
$('sort').setAttribute('aria-label', 'Sort files');
const collator = new Intl.Collator(undefined, {numeric: true});

function fileDetails(row) {
    if (row.querySelector('.cs-size')) return;
    decorateFileRow(row);
    const folder = row.dataset.folder === '1';
    const bytes = Number(row.dataset.size);
    const size = row.querySelector('.cs-size');
    const brief = row.querySelector('.info small');
    if (!folder && size && brief) {
        const label = bytes < 1024 ? bytes + (bytes === 1 ? ' byte' : ' bytes') :
            bytes < 1048576 ? (bytes / 1024).toFixed(1) + ' KiB' : (bytes / 1048576).toFixed(2) + ' MiB';
        size.textContent = label;
        brief.textContent = label + ' · ' + row.querySelector('.cs-date').textContent;
    }
    const icon = row.querySelector('.ico');
    if (icon) {
        const glyph = svg('Files');
        if (folder) glyph.classList.add('folder');
        else glyph.firstChild.setAttribute('d', 'M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4');
        icon.replaceChildren(glyph);
    }
}

function render() {
    fileHeader();
    files.classList.toggle('gridview', grid);
    $('layout').textContent = grid ? 'List view' : 'Grid view';
    $('layout').removeAttribute('aria-pressed');
    $('favorites').textContent = 'Favorites';
    $('favorites').setAttribute('aria-pressed', String(favoriteOnly));
    const text = $('search').value.trim().toLowerCase();
    const sort = $('sort').value;
    const all = rows().sort((a,b) => {
        const x = a.dataset, y = b.dataset;
        if (x.folder !== y.folder) return Number(y.folder) - Number(x.folder);
        if (sort === 'date') return Number(y.date) - Number(x.date);
        if (sort === 'size') return Number(y.size) - Number(x.size);
        return collator.compare(x.name, y.name);
    });
    let count = 0;
    const focus = files.contains(document.activeElement) ? document.activeElement : null;
    const batch = document.createDocumentFragment();
    for (const row of all) {
        fileDetails(row);
        const {name, url} = row.dataset;
        const fav = favorites.has(url);
        row.hidden = !name.toLowerCase().includes(text) || (favoriteOnly && !fav);
        const star = row.querySelector('.star');
        star.textContent = fav ? '★' : '☆';
        star.setAttribute('aria-label', 'Favorite ' + name);
        star.setAttribute('aria-pressed', String(fav));
        star.onclick = () => {
            if (favorites.has(url)) favorites.delete(url); else favorites.add(url);
            put('cs-favorites', [...favorites]);
            render();
        };
        row.querySelector('.btn')?.setAttribute('aria-label', 'Download ' + name);
        batch.append(row);
        if (!row.hidden) count++;
    }
    files.append(batch, empty);
    if (focus) (focus.closest('.item')?.hidden ? $('favorites') : focus).focus({preventScroll:true});
    $('status').textContent = (text || favoriteOnly ? count + ' of ' + all.length : all.length)
        + (all.length === 1 ? ' item' : ' items') + ' · Read-only';
    empty.hidden = count !== 0;
    message.textContent = !all.length ? 'This folder is empty.' :
        text ? 'No files match your filters.' : 'No favorites in this folder.';
    reset.hidden = !text && !favoriteOnly;
    syncSelection();
}
