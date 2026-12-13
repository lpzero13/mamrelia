// Apply the saved preferences before the first paint, defaulting to dark mode.
(() => {
  const root = document.documentElement;
  root.dataset.mode = 'dark';
  try {
    root.dataset.mode = localStorage.getItem('mamrelia-mode') || 'dark';
    root.classList.toggle('private', sessionStorage.getItem('mamrelia-mask') === 'yes');
  } catch { /* Storage is optional. */ }
})();
