import { computed, ref, watchEffect } from 'vue'
import { defineStore } from 'pinia'

export type ThemeMode = 'light' | 'dark' | 'system'

const STORAGE_KEY = 'syrh-theme'
const MODES: ThemeMode[] = ['light', 'dark', 'system']

function readStoredMode(): ThemeMode {
  try {
    const stored = localStorage.getItem(STORAGE_KEY) as ThemeMode | null
    return stored && MODES.includes(stored) ? stored : 'system'
  } catch {
    return 'system'
  }
}

export const useThemeStore = defineStore('theme', () => {
  const mode = ref<ThemeMode>(readStoredMode())

  const systemQuery =
    typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-color-scheme: dark)')
      : null
  const systemIsDark = ref(systemQuery?.matches ?? false)
  systemQuery?.addEventListener('change', (event) => {
    systemIsDark.value = event.matches
  })

  // Paper is always printed in the light theme (agent summary page D11).
  const printing = ref(false)
  window.addEventListener('beforeprint', () => (printing.value = true))
  window.addEventListener('afterprint', () => (printing.value = false))

  const isDark = computed(
    () => !printing.value && (mode.value === 'system' ? systemIsDark.value : mode.value === 'dark'),
  )

  // The same class is set before first paint by the inline script in index.html.
  // Synchronous, so the class is gone before the browser lays out the printed page.
  watchEffect(
    () => {
      document.documentElement.classList.toggle('dark', isDark.value)
    },
    { flush: 'sync' },
  )

  function setMode(next: ThemeMode) {
    mode.value = next
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      // Storage unavailable (private mode): the choice lasts for this page only.
    }
  }

  return { mode, isDark, setMode }
})
