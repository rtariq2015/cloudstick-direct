'use strict';
// No text from the terminal is HTML, script, trusted identity, or clipboard data.
(() => {
    const term = new Terminal({fontFamily: 'DejaVu Sans Mono, monospace', fontSize: 14,
        scrollback: 5000, allowProposedApi: false, allowTransparency: false,
        cursorBlink: true, convertEol: false, disableStdin: true,
        linkHandler: {activate: () => {}, hover: () => {}, leave: () => {}}});
    const fit = new FitAddon.FitAddon();
    term.loadAddon(fit);
    term.parser.registerOscHandler(52, () => true);
    term.open(document.getElementById('terminal'));
    document.addEventListener('click', event => {
        if (event.target.closest('a')) { event.preventDefault(); event.stopPropagation(); }
    }, true);
    document.addEventListener('contextmenu', event => event.preventDefault());
    // Native clipboard actions are the only paste path, including keyboard paste.
    document.addEventListener('paste', event => { event.preventDefault(); event.stopImmediatePropagation(); }, true);
    document.addEventListener('drop', event => { event.preventDefault(); event.stopImmediatePropagation(); }, true);
    document.addEventListener('dragover', event => event.preventDefault(), true);
    new QWebChannel(qt.webChannelTransport, channel => {
        const proxy = channel.objects.terminal;
        const token = proxy.generation;
        let alive = true;
        const encode = bytes => {
            let binary = '';
            for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
            return btoa(binary);
        };
        term.onData(data => {
            if (alive) proxy.input(token, encode(new TextEncoder().encode(data)));
        });
        term.onBinary(data => {
            if (alive) proxy.input(token, btoa(data));
        });
        const resize = () => {
            if (!alive || !document.getElementById('terminal').clientHeight) return;
            fit.fit();
            proxy.resize(token, term.cols, term.rows);
        };
        new ResizeObserver(resize).observe(document.getElementById('terminal'));
        term.attachCustomKeyEventHandler(event => {
            if ((event.ctrlKey && event.shiftKey && ['C', 'V', 'c', 'v'].includes(event.key)) ||
                (event.shiftKey && event.key === 'Insert')) return false;
            // Ctrl+C is intentionally left as terminal input.
            return true;
        });
        proxy.frame.connect((generation, sequence, encoded) => {
            if (!alive || token !== generation || encoded.length > 43692) return;
            const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
            term.write(bytes, () => { if (alive) proxy.acknowledge(token, sequence); });
        });
        proxy.command.connect((generation, action, value) => {
            if (!alive || token !== generation) return;
            if (action === 'paste') term.paste(value);
            else if (action === 'copy') proxy.copySelection(token, value, term.getSelection().slice(0, 32768));
            else if (action === 'clear') term.clear();
            else if (action === 'key') {
                const fixed = {Esc: '\x1b', Tab: '\t', 'Ctrl+C': '\x03'};
                const arrows = {Up: 'A', Down: 'B', Right: 'C', Left: 'D'};
                const data = fixed[value] || (arrows[value] ? '\x1b' +
                    (term.modes.applicationCursorKeysMode ? 'O' : '[') + arrows[value] : '');
                if (data) term.input(data, true);
            }
            else if (action === 'theme') {
                const dark = value === 'Dark';
                term.options.theme = {background: dark ? '#162234' : '#ffffff',
                    foreground: dark ? '#edf3fc' : '#17283f', cursor: dark ? '#77baff' : '#2465c7',
                    selectionBackground: dark ? '#325879' : '#b8d5fa'};
                document.body.style.backgroundColor = dark ? '#162234' : '#ffffff';
            }
        });
        window.addEventListener('pagehide', () => { alive = false; term.dispose(); });
        term.options.disableStdin = false;
        proxy.ready(token);
        resize();
        term.focus();
    });
})();
