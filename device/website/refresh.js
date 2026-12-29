const warning = el('div', null, 'drive-warning');
warning.setAttribute('role', 'alert');
warning.hidden = true;
const notice = el('span');
warning.append(notice);
const retry = button(warning, 'Try again', () => refreshFiles());
filebar.after(warning);

async function refreshFiles() {
    if (loading || document.hidden || active !== 'Files') return;
    loading = true;
    retry.disabled = $('refresh').disabled = true;
    live.textContent = 'Refreshing…';
    const controller = new AbortController();
    const limit = setTimeout(() => controller.abort(), 15000);
    try {
        const response = await fetch(location.pathname, {cache:'no-store', signal:controller.signal});
        if (!response.ok) {
            const error = new Error();
            error.status = response.status;
            throw error;
        }
        const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
        const incoming = doc.getElementById('files');
        if (!incoming) throw new Error();
        files.replaceChildren(...Array.from(incoming.children));
        files.hidden = false;
        warning.hidden = true;
        render();
        lastRefresh = Date.now();
        live.textContent = 'Updated at ' + new Date().toLocaleTimeString() + ' · Auto-refresh on';
    } catch (error) {
        selected.clear();
        files.replaceChildren();
        files.hidden = true;
        syncSelection();
        globalResults.replaceChildren();
        $('status').textContent = 'Listing unavailable';
        live.textContent = 'Refresh failed';
        notice.textContent = error.status === 503 ? 'CloudStick replied, but files are temporarily unavailable.' :
            error.status === 401 ? 'Sign in again to view files.' : 'Couldn’t load this folder. Check your connection or reopen Files.';
        warning.hidden = false;
    } finally {
        clearTimeout(limit);
        loading = false;
        retry.disabled = $('refresh').disabled = false;
    }
}
