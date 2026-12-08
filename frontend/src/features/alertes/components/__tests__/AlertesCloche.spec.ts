import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/alertes/api/alertes'
import type { Alerte } from '@/features/alertes/api/alertes'

import AlertesCloche from '../AlertesCloche.vue'

vi.mock('@/features/alertes/api/alertes', async (original) => ({
  ...(await original<typeof api>()),
  fetchCompte: vi.fn<typeof api.fetchCompte>(),
  fetchRecentes: vi.fn<typeof api.fetchRecentes>(),
  marquerVue: vi.fn<typeof api.marquerVue>(),
  toutMarquerVu: vi.fn<typeof api.toutMarquerVu>(),
}))

function alerte(id: number, nouvelle: boolean): Alerte {
  return {
    id,
    type: 1,
    type_nom: 'Fin de contrat',
    type_code: 'FIN_CONTRAT',
    agent: { id: 7, matricule: 'AR/0007/15', nom: 'Ilunga Kabeya' },
    objet_libelle: 'CDD du 01/01/2026 au 31/12/2026',
    echeance: '2026-12-31',
    jours_restants: 27,
    delai_jours: 30,
    etat: 'ouverte',
    etat_libelle: 'Ouverte',
    ouverte_le: '2026-12-04',
    fermee_le: null,
    nouvelle,
  }
}

async function mountCloche(nouvelles: number) {
  vi.mocked(api.fetchCompte).mockResolvedValue({ nouvelles })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/alertes', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  const wrapper = mount(AlertesCloche, { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return { wrapper, router }
}

describe('AlertesCloche', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })
  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('hides the badge at zero', async () => {
    const { wrapper } = await mountCloche(0)
    expect(wrapper.find('[data-test="cloche-badge"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="cloche"]').attributes('aria-label')).toContain('aucune')
  })

  it('shows the count, then « 9+ » past nine', async () => {
    const { wrapper } = await mountCloche(9)
    expect(wrapper.find('[data-test="cloche-badge"]').text()).toBe('9')
    const autre = await mountCloche(12)
    expect(autre.wrapper.find('[data-test="cloche-badge"]').text()).toBe('9+')
  })

  it('lists the recent alerts in the panel, new ones highlighted', async () => {
    vi.mocked(api.fetchRecentes).mockResolvedValue([alerte(1, true), alerte(2, false)])
    const { wrapper } = await mountCloche(1)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    const rows = wrapper.findAll('[data-test="cloche-alerte"]')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.classes()).toContain('nouvelle')
    expect(rows[1]!.classes()).not.toContain('nouvelle')
    expect(rows[0]!.text()).toContain('Fin de contrat')
    expect(rows[0]!.text()).toContain('AR/0007/15 Ilunga Kabeya')
    expect(rows[0]!.text()).toContain('31/12/2026')
    expect(wrapper.find('[data-test="cloche-voir-tout"]').attributes('href')).toBe('/alertes')
  })

  it('says when there is no open alert', async () => {
    vi.mocked(api.fetchRecentes).mockResolvedValue([])
    const { wrapper } = await mountCloche(0)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="cloche-vide"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="cloche-tout-vu"]').exists()).toBe(false)
  })

  it('marks an alert seen and opens the page on click', async () => {
    vi.mocked(api.fetchRecentes).mockResolvedValue([alerte(1, true)])
    vi.mocked(api.marquerVue).mockResolvedValue()
    const { wrapper, router } = await mountCloche(1)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    vi.mocked(api.fetchCompte).mockResolvedValue({ nouvelles: 0 })
    await wrapper.find('[data-test="cloche-alerte"]').trigger('click')
    await flushPromises()
    expect(api.marquerVue).toHaveBeenCalledWith(1)
    expect(router.currentRoute.value.path).toBe('/alertes')
    expect(wrapper.find('[data-test="cloche-badge"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="cloche-panneau"]').exists()).toBe(false)
  })

  it('does not mark an alert already seen', async () => {
    vi.mocked(api.fetchRecentes).mockResolvedValue([alerte(2, false)])
    const { wrapper, router } = await mountCloche(0)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    await wrapper.find('[data-test="cloche-alerte"]').trigger('click')
    await flushPromises()
    expect(api.marquerVue).not.toHaveBeenCalled()
    expect(router.currentRoute.value.path).toBe('/alertes')
  })

  it('marks all seen and empties the badge', async () => {
    vi.mocked(api.fetchRecentes).mockResolvedValue([alerte(1, true), alerte(3, true)])
    vi.mocked(api.toutMarquerVu).mockResolvedValue()
    const { wrapper } = await mountCloche(2)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    await wrapper.find('[data-test="cloche-tout-vu"]').trigger('click')
    await flushPromises()
    expect(api.toutMarquerVu).toHaveBeenCalled()
    expect(wrapper.find('[data-test="cloche-badge"]').exists()).toBe(false)
    expect(wrapper.findAll('.alerte.nouvelle')).toHaveLength(0)
  })

  it('closes on Escape and on a click outside', async () => {
    vi.mocked(api.fetchRecentes).mockResolvedValue([])
    const { wrapper } = await mountCloche(0)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    await wrapper.find('.cloche').trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[data-test="cloche-panneau"]').exists()).toBe(false)
    await wrapper.find('[data-test="cloche"]').trigger('click')
    await flushPromises()
    document.body.click()
    await flushPromises()
    expect(wrapper.find('[data-test="cloche-panneau"]').exists()).toBe(false)
  })

  it('refreshes the count on navigation and every five minutes', async () => {
    vi.useFakeTimers()
    const { router } = await mountCloche(1)
    expect(api.fetchCompte).toHaveBeenCalledTimes(1)
    await router.push('/alertes')
    await flushPromises()
    expect(api.fetchCompte).toHaveBeenCalledTimes(2)
    vi.advanceTimersByTime(5 * 60 * 1000)
    expect(api.fetchCompte).toHaveBeenCalledTimes(3)
  })
})
