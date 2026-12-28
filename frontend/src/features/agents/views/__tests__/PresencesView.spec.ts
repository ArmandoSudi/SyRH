import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/presences'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import PresencesView from '../PresencesView.vue'

vi.mock('@/features/agents/api/presences', async (original) => ({
  ...(await original<typeof api>()),
  fetchPresences: vi.fn<typeof api.fetchPresences>(),
}))
vi.mock('@/features/referentiels/api/referentiels')

const JOURS: api.JoursPresence = {
  attendus: 21,
  presents: 18,
  formation: 0,
  absents: { 3: 2, 4: 1 },
  taux: 9.5,
}
const etat = (extra: Partial<api.EtatPresence> = {}): api.EtatPresence => ({
  mois: '2025-03',
  debut: '2025-03-01',
  fin: '2025-03-31',
  complet: true,
  unite_nom: null,
  types: [
    { id: 3, nom: 'Absence injustifiée', compte: true },
    { id: 4, nom: 'Congé annuel', compte: false },
  ],
  total: JOURS,
  agents: [
    { agent: 7, matricule: 'AR/0007/20', agent_nom: 'Mukendi Aline', unite_nom: null, ...JOURS },
  ],
  services: [{ unite: 5, code: 'DRH', nom: 'Direction RH', niveau: 0, agents: 4, ...JOURS }],
  en_attente: 0,
  ...extra,
})

async function monter() {
  const vide = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: vide },
      { path: '/agents/:id', name: 'agents-fiche', component: vide },
    ],
  })
  await router.push('/')
  const wrapper = mount(PresencesView, {
    global: { plugins: [PrimeVue, router], stubs: { teleport: true } },
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
  vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  vi.mocked(api.fetchPresences).mockResolvedValue(etat())
})
afterEach(() => {
  vi.unstubAllGlobals()
})

describe('PresencesView', () => {
  it('shows the totals and each agent, the types that count marked', async () => {
    const wrapper = await monter()
    const resume = wrapper.get('[data-test="presences-resume"]').text()
    expect(resume).toContain('21')
    expect(resume).toContain('9,5 %')
    const liste = wrapper.get('[data-test="presences-liste"]')
    expect(liste.findAll('th').map((th) => th.text())).toEqual([
      'Agent', 'Attendus', 'Présents', 'Absence injustifiée\u00a0*', 'Congé annuel', 'Absentéisme',
    ]) // prettier-ignore
    expect(liste.text()).toContain('AR/0007/20 · Sans service')
    expect(liste.get('a').attributes('href')).toBe('/agents/7#absences')
    expect(wrapper.find('[data-test="presences-attente"]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Arrêté au')
  })

  it('switches to the services', async () => {
    const wrapper = await monter()
    await wrapper.findAll('[data-test="presences-vue"] button')[1]!.trigger('click')
    const liste = wrapper.get('[data-test="presences-liste"]').text()
    expect(liste).toContain('Direction RH')
    expect(liste).toContain('4 agents')
    expect(liste).not.toContain('Mukendi')
  })

  it('changes month, and the Excel link follows', async () => {
    const wrapper = await monter()
    vi.mocked(api.fetchPresences).mockResolvedValue(etat({ mois: '2025-02' }))
    await wrapper.get('[data-test="presences-precedent"]').trigger('click')
    await flushPromises()
    expect(api.fetchPresences).toHaveBeenLastCalledWith('2025-02', null)
    expect(wrapper.get('[data-test="presences-mois"]').text()).toBe('février 2025')
    expect(wrapper.get('[data-test="presences-export"]').attributes('href')).toBe(
      '/api/agents/presences/export/?mois=2025-02',
    )
    expect(api.exportPresencesUrl('2025-02', 5)).toContain('?mois=2025-02&unite=5')
  })

  it('stops at the current month, says where it is cut and what is pending', async () => {
    vi.mocked(api.fetchPresences).mockResolvedValue(
      etat({ mois: '2999-01', fin: '2999-01-12', complet: false, en_attente: 2 }),
    )
    const wrapper = await monter()
    expect(wrapper.get('[data-test="presences-suivant"]').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Arrêté au 12/01/2999.')
    expect(wrapper.get('[data-test="presences-attente"]').text()).toContain('2 absences')
    expect(api.formatTaux(null)).toBe('—')
  })

  it('says when the report cannot be loaded', async () => {
    vi.mocked(api.fetchPresences).mockRejectedValue(new ApiError(403, 'Refusé.'))
    const wrapper = await monter()
    expect(wrapper.get('[data-test="presences-erreur"]').text()).toContain('Refusé.')
  })
})
