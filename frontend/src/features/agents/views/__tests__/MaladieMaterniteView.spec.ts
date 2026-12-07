import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/maladies'
import * as referentiels from '@/features/referentiels/api/referentiels'

import MaladieMaterniteView from '../MaladieMaterniteView.vue'

vi.mock('@/features/agents/api/maladies')
vi.mock('@/features/referentiels/api/referentiels')

const LIGNE: api.AbsencePaie = {
  id: 1,
  agent: 7,
  matricule: 'AR/0007/20',
  agent_nom: 'Mukendi Aline',
  unite_nom: 'Bureau carrières',
  type_nom: 'Maternité',
  nature: 'maternite',
  effet_paie: 'transport_retenu',
  effet_paie_libelle: 'Transport non versé',
  date_debut: '2025-02-10',
  fin_effective: '2025-05-09',
  du: '2025-02-10',
  au: '2025-02-28',
  jours: 19,
}
const mois = (m: string, absences = [LIGNE]): api.MoisPaie => ({
  mois: m,
  debut: `${m}-01`,
  fin: `${m}-28`,
  absences,
})

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/agents/:id', name: 'agents-fiche', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  const wrapper = mount(MaladieMaterniteView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return wrapper
}

describe('MaladieMaterniteView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
    vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(mois('2025-02'))
  })
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lists the leave of the month with its days and effect on pay', async () => {
    const wrapper = await mountView()
    expect(api.fetchAbsencesPaie).toHaveBeenCalledWith(null, null)
    expect(wrapper.get('[data-test="paie-mois"]').text()).toBe('février 2025')
    expect(wrapper.get('[data-test="paie-jours"]').text()).toBe('19 jours')
    expect(wrapper.get('[data-test="paie-effet"]').text()).toBe('Transport non versé')
    expect(wrapper.get('[data-test="paie-agent"]').attributes('href')).toBe('/agents/7#absences')
  })

  it('changes month and service', async () => {
    const wrapper = await mountView()
    vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(mois('2025-01', []))
    await wrapper.get('[data-test="paie-precedent"]').trigger('click')
    await flushPromises()
    expect(api.fetchAbsencesPaie).toHaveBeenLastCalledWith('2025-01', null)
    expect(wrapper.get('[data-test="paie-liste"]').text()).toContain('Aucun congé')
    await wrapper.findComponent({ name: 'TreeSelect' }).vm.$emit('update:modelValue', { 4: true })
    await flushPromises()
    expect(api.fetchAbsencesPaie).toHaveBeenLastCalledWith('2025-01', 4)
  })

  it('says when the list cannot be loaded', async () => {
    vi.mocked(api.fetchAbsencesPaie).mockRejectedValue(new Error('Accès refusé'))
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="paie-erreur"]').text()).toContain('Accès refusé')
  })
})
