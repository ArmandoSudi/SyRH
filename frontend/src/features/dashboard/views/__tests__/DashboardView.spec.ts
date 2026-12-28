import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import * as alertesApi from '@/features/alertes/api/alertes'
import * as authApi from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/dashboard/api/pilotage'

import DashboardView from '../DashboardView.vue'

vi.mock('@/features/auth/api/auth')
vi.mock('@/features/alertes/api/alertes')
vi.mock('@/features/dashboard/api/pilotage', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchEffectif: vi.fn<typeof api.fetchEffectif>(),
  fetchAbsenteisme: vi.fn<typeof api.fetchAbsenteisme>(),
  fetchMasseSalariale: vi.fn<typeof api.fetchMasseSalariale>(),
  fetchDepenses: vi.fn<typeof api.fetchDepenses>(),
}))

async function mountWithGroups(groups: string[], permissions: string[] = [], recoit = false) {
  vi.mocked(authApi.login).mockResolvedValue({
    id: 1,
    username: 'u',
    first_name: '',
    last_name: '',
    email: '',
    groups,
    permissions,
    agent: null,
    recoit_alertes: recoit,
    resume_quotidien: true,
    inactivite: 30,
  })
  await useAuthStore().login('u', 'p')
  return mount(DashboardView, { global: { plugins: [PrimeVue], stubs: { RouterLink: true } } })
}

const service = Array.from({ length: 10 }, (_, n) => ({ nom: `Service ${n}`, nombre: 2 }))
const EFFECTIF: api.Effectif = {
  jour: '2026-12-28',
  effectif: 20,
  hors_effectif: 2,
  engagements: 3,
  sorties: 1,
  evolution: [{ mois: '2026-12', valeur: 20 }],
  repartitions: {
    service,
    categorie: [],
    grade: [],
    age: [],
    sexe: [
      { nom: 'Masculin', nombre: 15 },
      { nom: 'Féminin', nombre: 5 },
    ],
  },
  departs: [
    { agent: 4, nom: 'Kabongo', service: 'Paie', date: '2026-12-01', motif: 'Retraite' },
    { agent: 5, nom: 'Ilunga', service: 'Paie', date: '2027-01-31', motif: 'Fin de contrat' },
  ],
}

describe('DashboardView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    vi.mocked(api.fetchEffectif).mockResolvedValue(EFFECTIF)
    vi.mocked(api.fetchAbsenteisme).mockResolvedValue({
      mois: [
        { mois: '2026-11', valeur: null },
        { mois: '2026-12', valeur: 4.5 },
      ],
    })
  })

  it('tells a user without profile to contact the administrator', async () => {
    const wrapper = await mountWithGroups([])

    expect(wrapper.get('[data-test="no-profile"]').text()).toContain('Aucun profil')
  })

  it('shows no notice to a user with a profile', async () => {
    const wrapper = await mountWithGroups(['Formation'])

    expect(wrapper.find('[data-test="no-profile"]').exists()).toBe(false)
  })

  it('shows « Mes alertes » to the users who receive alerts only', async () => {
    vi.mocked(alertesApi.fetchAlertes).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    })
    const other = await mountWithGroups(['Rémunération'], ['accounts.access_agents'])
    expect(other.find('[data-test="mes-alertes"]').exists()).toBe(false)
    expect(other.find('[data-test="echeances-enfants"]').exists()).toBe(false)
    const recipient = await mountWithGroups(['Gestion de carrière'], [], true)
    expect(recipient.find('[data-test="mes-alertes"]').exists()).toBe(true)
  })

  it('shows the staff, its splits and the departures', async () => {
    const wrapper = await mountWithGroups(['Formation'], ['accounts.access_agents'])
    await flushPromises()
    expect(wrapper.get('[data-test=effectif]').text()).toContain('20')
    const repartition = wrapper.get('[data-test=repartition]')
    expect(repartition.findAll('li')).toHaveLength(8)
    expect(repartition.find('li').text()).toContain('10 %')
    await wrapper.get('[data-test=repartition-suite]').trigger('click')
    expect(repartition.findAll('li')).toHaveLength(10)
    await repartition.findAll('button')[3]!.trigger('click')
    expect(repartition.findAll('li').map((li) => li.text())).toEqual([
      'Masculin15 75 %',
      'Féminin5 25 %',
    ])
    const departs = wrapper.findAll('[data-test=depart]').map((d) => d.text())
    expect(departs[0]).toContain('En retard')
    expect(departs[1]).not.toContain('En retard')
  })

  it('asks only for what the user may read, and one failure leaves the rest', async () => {
    vi.mocked(api.fetchEffectif).mockRejectedValue(new Error('Panne'))
    const wrapper = await mountWithGroups(
      ['Administration du personnel'],
      ['accounts.access_agents', 'accounts.access_personnel'],
    )
    await flushPromises()
    expect(wrapper.get('[data-test=bloc-erreur]').text()).toContain('Panne')
    const absenteisme = wrapper.get('[data-test=absenteisme]')
    expect(absenteisme.get('strong').text()).toBe('4,5 %')
    await absenteisme.findAll('[data-test=colonne-mois]')[0]!.trigger('mouseenter')
    expect(absenteisme.get('strong').text()).toBe('Sans donnée')
    expect(api.fetchMasseSalariale).not.toHaveBeenCalled()
    expect(api.fetchDepenses).not.toHaveBeenCalled()
  })
})
