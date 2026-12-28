import type { Router } from 'vue-router'

import { setUnauthorizedHandler } from '@/shared/utils/http'
import { useAuthStore } from '@/features/auth/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    /** Page title, shown in the top bar and the browser tab. */
    title?: string
    /** Open to anonymous visitors (the login page). */
    public?: boolean
    /** Permission needed to open the screen; see shared/utils/modules.ts. */
    permission?: string
  }
}

export const LOGIN_PATH = '/connexion'

/**
 * Where to go after signing in. Only paths inside the application are
 * honoured, so a crafted link cannot bounce the user to another site.
 */
export function safeRedirect(value: unknown): string {
  if (typeof value !== 'string') return '/'
  const isLocalPath = value.startsWith('/') && !value.startsWith('//') && !value.includes('\\')
  if (!isLocalPath || value.split(/[?#]/)[0] === LOGIN_PATH) return '/'
  return value
}

/** Django admin signs in here too, and is not a screen of this application (hardening D7). */
export function versAdmin(chemin: string): boolean {
  if (!/^\/admin(\/|$)/.test(chemin)) return false
  window.location.assign(chemin)
  return true
}

/** Routes are protected by default; a route opts out with `meta.public`. */
export function installAuthGuards(router: Router) {
  router.beforeEach(async (to) => {
    const auth = useAuthStore()
    try {
      await auth.init()
    } catch {
      // API unreachable: treat as anonymous; the login page reports the failure.
    }

    if (to.meta.public) {
      if (!auth.isAuthenticated || to.path !== LOGIN_PATH) return true
      const suite = safeRedirect(to.query.redirect)
      return versAdmin(suite) ? false : suite
    }
    if (!auth.isAuthenticated) {
      const query = to.fullPath === '/' ? {} : { redirect: to.fullPath }
      return { path: LOGIN_PATH, query }
    }
    return true
  })

  // The session expired while the user was working: back to the login page,
  // remembering the screen they were on.
  setUnauthorizedHandler(() => {
    useAuthStore().clear()
    const current = router.currentRoute.value
    if (current.path === LOGIN_PATH) return
    const query = current.fullPath === '/' ? {} : { redirect: current.fullPath }
    void router.push({ path: LOGIN_PATH, query })
  })
}
