// Apply the saved theme before first paint to avoid a light flash.
;(function () {
  var mode = 'system'
  try {
    mode = localStorage.getItem('syrh-theme') || 'system'
  } catch {
    // No storage: the system theme.
  }
  var dark =
    mode === 'dark' ||
    (mode !== 'light' && window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', dark)
})()
