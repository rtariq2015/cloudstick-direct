// Keep cloud verification separate from local storage inventory.
const summaryCard = card(pages.Overview, 'Drive and backup');
pages.Overview.insertBefore(summaryCard, overview);
const summaryGrid = el('div', null, 'cs-summary');
summaryCard.append(summaryGrid);
function summaryItem(title, detail, action, destination) {
    const item = el('div');
    const state = el('strong', 'Not checked');
    item.append(el('small', title), state, el('p', detail, 'cs-help'));
    button(item, action, () => nav[destination].click());
    summaryGrid.append(item);
    return state;
}
const driveState = summaryItem('USB files', 'Browse shared files.', 'Browse files', 'Files');
const copyState = summaryItem('Recovery copies', 'Local archives require a checksum check.', 'Inspect storage', 'USB & Storage');
const cloudState = summaryItem('Filen backup', 'Open Backup in Manager to compare a saved file with Filen.', 'Check network', 'Network');
copyState.textContent = 'Inspect storage to check';
cloudState.textContent = 'Verification required';
const stamp = el('p', '', 'cs-help');
stamp.setAttribute('role','status');
summaryCard.append(stamp);
const shortcuts = el('div', null, 'cs-actions');
summaryCard.append(shortcuts);
button(shortcuts, 'Display preferences', () => nav.Settings.click());
button(shortcuts, 'Remote connection', () => nav['Remote Access'].click());
function inventoryLabel(b) {
    if (!b?.available || !Number.isSafeInteger(b.compressed_backups) || b.compressed_backups < 0)
        return 'Inventory unavailable';
    if (b.invalid_entries > 0) return 'Review inventory';
    return b.compressed_backups === 1 ? '1 local archive' : b.compressed_backups + ' local archives';
}
// The Pi serves one request at a time on each listener. Do not start the
// health deadline behind a pending inventory audit on this connection.
let pendingStorage = null;
function loadStorageManager() {
    if (!pendingStorage) {
        pendingStorage = readStorage().finally(() => { pendingStorage = null; });
    }
    return pendingStorage;
}
async function loadHealth() {
    if (healthBusy) return;
    healthBusy = true;

    metrics.textContent = pendingStorage ? 'Waiting for storage check…' : 'Checking device…';
    driveState.textContent = 'Checking…';
    stamp.textContent = '';
    try {
        if (pendingStorage) await pendingStorage;
        if (active !== 'Overview') return;
        metrics.textContent = 'Checking device…';
        const r = await fetch('/?cs4=health', {cache:'no-store', signal:AbortSignal.timeout(15000)});
        if (!r.ok) throw Error();
        const d = await r.json();
        if (![d.ram,d.total,d.uptime,d.swap].every(Number.isFinite)) throw Error();
        driveState.textContent = 'Available for browsing';
        stamp.textContent = 'Device checked at ' + new Date().toLocaleTimeString();
        const values = [
            ['Available RAM', d.ram + ' / ' + d.total + ' MiB'],
            ['Temperature', d.temperature == null ? 'Unavailable' : Number(d.temperature).toFixed(1) + ' °C'],
            ['Wi-Fi signal', d.wifi == null ? 'Unavailable' : d.wifi + ' dBm'],
            ['Uptime', Math.floor(d.uptime/3600)+'h '+Math.floor(d.uptime%3600/60)+'m'],
            ['Swap used', d.swap+' MiB']
        ];
        metrics.replaceChildren();
        for (const [key, value] of values) {
            const item = el('div',null,'cs-stat');
            item.append(el('small',key),el('div',value,'metric'));
            if (key==='Wi-Fi signal' && d.wifi!=null && d.wifi<=-80)
                item.append(el('small','Very weak signal','cs-warn'));
            metrics.append(item);
        }
    } catch {
        driveState.textContent = 'Access unconfirmed';
        metrics.textContent = 'Device status unavailable. Refresh to retry.';
        lastRefresh = 0;
    } finally {
        healthBusy = false;
    }
}
