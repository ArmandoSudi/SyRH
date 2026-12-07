import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/conges'
import type { Planning } from '@/features/agents/api/conges'
import * as referentiels from '@/features/referentiels/api/referentiels'

import PlanningCongesView from '../PlanningCongesView.vue'

vi.mock('@/features/agents/api/conges', async (original) => ({
  ...(await original<typeof api>()),
  fetchPlanning: vi.fn<typeof api.fetchPlanning>(),
}))
vi.mock('@/features/referentiels/api/referentiels')

function planning(mois = '2025-06', extra: Partial<Planning> = {}): Planning {
  return {
    mois,
    debut: `${mois}-01`,
    fin: `${mois}-30`,
    jours_feries: [{ date: '2025-06-30', nom: 'Indépendance' }],
    agents: [
      {
        id: 7, matricule: 'AR/0007/20', nom: 'Mukendi Patrick', unite: 'Bureau carrières',
        conges: [
          { id: 1, type_nom: 'Congé annuel', date_debut: '2025-06-02',
            fin_effective: '2025-06-06', statut: 'validee' },
          { id: 2, type_nom: 'Congé annuel', date_debut: '2025-06-23',
            fin_effective: '2025-07-04', statut: 'soumise' },
        ],
      },
    ],
    ...extra,
  } // prettier-ignore
}

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/agents/:id', name: 'agents-fiche', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  const wrapper = mount(PlanningCongesView, {
    global: { plugins: [PrimeVue, router] },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

describe('PlanningCongesView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
    vi.mocked(api.fetchPlanning).mockResolvedValue(planning())
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows the month as a grid: rest days shaded, leave filled or hatched', async () => {
    const wrapper = await mountView()
    expect(api.fetchPlanning).toHaveBeenCalledWith(null, null)
    expect(wrapper.get('[data-test="planning-mois"]').text()).toBe('juin 2025')
    const jours = wrapper.findAll('[data-test="planning-jour"]')
    expect(jours).toHaveLength(30)
    // 1 June 2025 is a Sunday; 30 June a holiday.
    expect(jours[0]!.classes()).toContain('repos')
    expect(jours[1]!.classes()).not.toContain('repos')
    expect(jours[29]!.attributes('title')).toBe('Indépendance')
    const cases = wrapper.findAll('[data-test="planning-case"]')
    expect(cases[1]!.classes()).toEqual(expect.arrayContaining(['conge', 'validee']))
    expect(cases[1]!.attributes('title')).toContain('validé')
    expect(cases[7]!.classes()).not.toContain('conge')
    expect(cases[23]!.classes()).toEqual(expect.arrayContaining(['conge', 'attente']))
    expect(cases[29]!.attributes('title')).toContain('Indépendance')
    expect(wrapper.get('[data-test="planning-agent"]').attributes('href')).toBe(
      '/agents/7#conge-annuel',
    )
  })

  it('moves to the previous and next month', async () => {
    const wrapper = await mountView()
    vi.mocked(api.fetchPlanning).mockResolvedValue(planning('2025-07'))
    await wrapper.get('[data-test="planning-suivant"]').trigger('click')
    await flushPromises()
    expect(api.fetchPlanning).toHaveBeenLastCalledWith('2025-07', null)
    expect(wrapper.get('[data-test="planning-mois"]').text()).toBe('juillet 2025')
    vi.mocked(api.fetchPlanning).mockResolvedValue(planning('2025-06'))
    await wrapper.get('[data-test="planning-precedent"]').trigger('click')
    await wrapper.get('[data-test="planning-precedent"]').trigger('click')
    await flushPromises()
    expect(api.fetchPlanning).toHaveBeenLastCalledWith('2025-05', null)
  })

  it('filters by service and says when nobody is in service', async () => {
    const wrapper = await mountView()
    vi.mocked(api.fetchPlanning).mockResolvedValue(planning('2025-06', { agents: [] }))
    await wrapper.findComponent({ name: 'TreeSelect' }).vm.$emit('update:modelValue', { 4: true })
    await flushPromises()
    expect(api.fetchPlanning).toHaveBeenLastCalledWith('2025-06', 4)
    expect(wrapper.find('[data-test="planning-vide"]').exists()).toBe(true)
  })
})
