import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/agents'

import EcheancesEnfantsCard from '../EcheancesEnfantsCard.vue'

vi.mock('@/features/agents/api/agents')

const ROW: api.EcheanceEnfant = {
  id: 5,
  nom: 'Kasongo',
  postnom: 'Ilunga',
  prenom: 'David',
  sexe: 'M',
  date_naissance: '2001-12-20',
  date_limite: '2026-12-20',
  jours_restants: 23,
  agent: { id: 3, matricule: 'ARPTC/0003/2010', nom: 'Ilunga Kasongo Jean-Pierre' },
}

async function mounted() {
  const wrapper = mount(EcheancesEnfantsCard, {
    global: { plugins: [PrimeVue], stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  return wrapper
}

describe('EcheancesEnfantsCard', () => {
  beforeEach(() => vi.resetAllMocks())

  it('lists the children reaching 25 within 90 days, with their parent', async () => {
    vi.mocked(api.fetchEcheancesEnfants).mockResolvedValue([ROW])
    const wrapper = await mounted()
    expect(api.fetchEcheancesEnfants).toHaveBeenCalledWith(90)
    const row = wrapper.get('[data-test="echeance-enfant"]')
    expect(row.text()).toContain('Kasongo Ilunga David')
    expect(row.text()).toContain('Fils de Ilunga Kasongo Jean-Pierre (ARPTC/0003/2010)')
    expect(row.text()).toContain('25 ans le 20/12/2026')
    expect(row.text()).toContain('Dans 23 jours')
    expect(wrapper.getComponent(RouterLinkStub).props('to')).toBe('/agents/3')
  })

  it('says when no child reaches the limit', async () => {
    vi.mocked(api.fetchEcheancesEnfants).mockResolvedValue([])
    const wrapper = await mounted()
    expect(wrapper.get('[data-test="echeances-enfants-vide"]').text()).toContain('Aucun enfant')
  })
})
