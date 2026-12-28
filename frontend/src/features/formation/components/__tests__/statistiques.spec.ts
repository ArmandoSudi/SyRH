import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import * as api from '@/features/formation/api/statistiques'
import StatistiquesTab from '@/features/formation/components/StatistiquesTab.vue'

vi.mock('@/features/formation/api/statistiques', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchStatistiques: vi.fn<typeof api.fetchStatistiques>(),
}))

const RANG: api.RangFormation = {
  cle: '1',
  nom: 'Service Social',
  effectif: 8,
  part: 12.5,
  agents: 1,
  participations: 2,
  heures: 26,
  cout: '550.00',
}
const LUES: api.Statistiques = {
  annee: 2026,
  jour: '2026-12-31',
  total: RANG,
  lectures: {
    service: [RANG],
    sexe: [{ ...RANG, nom: 'Féminin' }],
    categorie: [],
    formation: [{ ...RANG, nom: 'Excel', part: null, effectif: 0 }],
  },
  a_saisir: 1,
  sans_cout: 2,
  sans_participant: '0.00',
}

beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
})
afterEach(() => vi.clearAllMocks())

describe('« Statistiques »', () => {
  it('shows the figures, what is missing, and the reading chosen', async () => {
    vi.mocked(api.fetchStatistiques).mockResolvedValue(LUES)
    const wrapper = mount(StatistiquesTab, { global: { plugins: [PrimeVue, ToastService] } })
    await flushPromises()
    expect(wrapper.get('[data-test=stats-chiffres]').text()).toContain('1 sur 8')
    const reserves = wrapper.get('[data-test=stats-reserves]').text()
    expect(reserves).toContain('1 présence à saisir ; 2 sessions sans coût.')
    expect(wrapper.get('[data-test=stats]').text()).toContain('12,5 %')
    await wrapper.findAll('[data-test=stats-lecture] button')[3]!.trigger('click')
    const table = wrapper.get('[data-test=stats]').text()
    expect(table).toContain('Excel')
    expect(table).not.toContain('Effectif')
  })
})
