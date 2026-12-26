/* Aplica o tema antes da primeira pintura. Sem escolha salva, segue o sistema. */
(function () {
    const saved = localStorage.getItem('darkMode');
    window.prefersDarkTheme = saved === null
        ? !window.matchMedia('(prefers-color-scheme: light)').matches
        : saved !== 'false';
    document.documentElement.classList.toggle('light', !window.prefersDarkTheme);
})();
