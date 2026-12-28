import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as authApi from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'

import InactiviteGarde from '../InactiviteGarde.vue'

vi.mock('@/features/auth/api/auth')

const MINUTE = 60_000

async function monter() {
  const page = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/connexion', component: page },
      { path: '/agents', component: page },
    ],
  })
  await router.push('/agents')
  useAuthStore().user = { inactivite: 30 } as authApi.User
  const wrapper = mount(InactiviteGarde, { global: { plugins: [router, PrimeVue] } })
  return { wrapper, router }
}

const averti = () => document.body.textContent?.includes('Êtes-vous toujours là ?')
const geste = () => window.dispatchEvent(new Event('keydown'))

describe('InactiviteGarde', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.resetAllMocks()
    vi.mocked(authApi.logout).mockResolvedValue()
    vi.mocked(authApi.fetchMe).mockResolvedValue({} as authApi.User)
    setActivePinia(createPinia())
  })
  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('warns, then signs out and says why', async () => {
    const { wrapper, router } = await monter()
    await vi.advanceTimersByTimeAsync(28 * MINUTE)
    expect(averti()).toBe(false)
    await vi.advanceTimersByTimeAsync(1.5 * MINUTE)
    expect(averti()).toBe(true)
    await vi.advanceTimersByTimeAsync(MINUTE)
    expect(authApi.logout).toHaveBeenCalledOnce()
    expect(router.currentRoute.value.query).toEqual({ redirect: '/agents', inactif: '' })
    wrapper.unmount()
  })

  it('a gesture keeps the session, and the server hears of it', async () => {
    const { wrapper } = await monter()
    await vi.advanceTimersByTimeAsync(29.5 * MINUTE)
    geste()
    await vi.advanceTimersByTimeAsync(29.5 * MINUTE)
    expect(authApi.logout).not.toHaveBeenCalled()
    expect(authApi.fetchMe).toHaveBeenCalledOnce()
    wrapper.unmount()
  })
})
