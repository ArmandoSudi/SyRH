import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/alertes/api/alertes'
import type { Alerte } from '@/features/alertes/api/alertes'
import { useAlertesStore } from '@/features/alertes/stores/alertes'

import MesAlertesCard from '../MesAlertesCard.vue'

vi.mock('@/features/alertes/api/alertes', async (original) => ({
  ...(await original<typeof api>()),
  fetchAlertes: vi.fn<typeof api.fetchAlertes>(),
}))

function alerte(id: number, nouvelle = false): Alerte {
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

async function mountCard(results: Alerte[]) {
  vi.mocked(api.fetchAlertes).mockResolvedValue({
    count: results.length,
    next: null,
    previous: null,
    results,
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }],
  })
  const wrapper = mount(MesAlertesCard, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return wrapper
}

describe('MesAlertesCard', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })

  it('shows the unseen count and the five soonest open alerts', async () => {
    useAlertesStore().nouvelles = 3
    const wrapper = await mountCard([1, 2, 3, 4, 5, 6, 7].map((id) => alerte(id, id === 1)))
    expect(api.fetchAlertes).toHaveBeenCalledWith({ etat: 'ouverte', type: null, page: 1 })
    expect(wrapper.get('[data-test="mes-alertes-nouvelles"]').text()).toBe('3 nouvelles')
    const rows = wrapper.findAll('[data-test="mes-alertes-ligne"]')
    expect(rows).toHaveLength(5)
    expect(rows[0]!.text()).toContain('Nouvelle')
    expect(rows[1]!.text()).not.toContain('Nouvelle')
    expect(rows[0]!.text()).toContain('31/12/2026')
    expect(wrapper.get('[data-test="mes-alertes-tout"]').attributes('href')).toBe('/alertes')
  })

  it('says when there is no open alert', async () => {
    const wrapper = await mountCard([])
    expect(wrapper.get('[data-test="mes-alertes-nouvelles"]').text()).toBe('Aucune nouvelle')
    expect(wrapper.find('[data-test="mes-alertes-vide"]').exists()).toBe(true)
  })

  it('reloads after a mark elsewhere', async () => {
    await mountCard([alerte(1, true)])
    useAlertesStore().version++
    await flushPromises()
    expect(api.fetchAlertes).toHaveBeenCalledTimes(2)
  })

  it('reports an error', async () => {
    vi.mocked(api.fetchAlertes).mockRejectedValue(new Error('Hors ligne'))
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }],
    })
    const wrapper = mount(MesAlertesCard, { global: { plugins: [PrimeVue, router] } })
    await flushPromises()
    expect(wrapper.get('[data-test="mes-alertes-erreur"]').text()).toContain('Hors ligne')
  })
})
