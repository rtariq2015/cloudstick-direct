const wide = matchMedia('(min-width:851px)');
sidebar.id = 'main-navigation';
menu.setAttribute('aria-controls', sidebar.id);
function syncMenu() {
    const expanded = wide.matches ? !shell.classList.contains('cs-collapsed') : sidebar.classList.contains('cs-open');
    menu.setAttribute('aria-expanded', String(expanded));
}
menu.addEventListener('click', syncMenu);
wide.addEventListener('change', () => { sidebar.classList.remove('cs-open'); syncMenu(); });
for (const [name, control] of Object.entries(nav)) {
    const heading = pages[name].querySelector('h2');
    heading.tabIndex = -1;
    control.addEventListener('click', () => {
        syncMenu();
        heading.focus({preventScroll:true});
    });
}
document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && sidebar.classList.contains('cs-open')) {
        sidebar.classList.remove('cs-open');
        syncMenu();
        menu.focus();
    }
});
queueMicrotask(syncMenu);
