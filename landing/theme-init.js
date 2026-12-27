(() => {
    try {
        const theme = localStorage.getItem('nsq-theme');
        if (theme === 'light' || theme === 'dark') {
            document.documentElement.dataset.theme = theme;
        }
    } catch (error) {
        console.warn('Theme preference could not be loaded:', error);
    }
})();
