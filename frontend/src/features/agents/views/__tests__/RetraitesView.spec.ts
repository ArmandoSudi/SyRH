import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/retraites'
import type { LigneRetraite, Prevision } from '@/features/agents/api/retraites'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import RetraitesView from '../RetraitesView.vue'

vi.mock('@/features/agents/api/retraites', async (original) => ({
  ...(await original<typeof api>()),
  fetchPrevision: vi.fn<typeof api.fetchPrevision>(),
}))
vi.mock('@/features/referentiels/api/referentiels')

function ligne(id: number, extra: Partial<LigneRetraite['retraite']> = {}): LigneRetraite {
  return {
    id,
    matricule: `ARPTC/000${id}/2008`,
    nom: `Agent ${id}`,
    unite: 'Bureau Carrière',
    fonction: 'Attaché',
    date_naissance: '1962-02-28',
    date_engagement: '2008-01-01',
    retraite: {
      date: '2027-02-27',
      motif: 'age',
      motif_nom: "Limite d'âge",
      date_age: '2027-02-27',
      date_carriere: null,
      marque: null,
      carriere_suspendue: false,
      donnees_incompletes: false,
      date_sortie: null,
      ...extra,
    },
  }
}

const PREVISION: Prevision = {
  date: '2026-12-03',
  seuils: { age: 65, carriere: 30 },
  horizon: 2,
  en_retard: [ligne(1, { date: '2026-10-31', marque: 'retard' })],
  annees: [
    { annee: 2026, agents: [] },
    {
      annee: 2027,
      agents: [
        ligne(2, { marque: '3' }),
        ligne(3, {
          motif: 'carriere',
          motif_nom: '30 ans de carrière',
          marque: '12',
          carriere_suspendue: true,
          date_sortie: '2027-06-30',
        }),
      ],
    },
  ],
}

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/agents/retraites', component: RetraitesView },
      { path: '/agents/:id(\\d+)', name: 'agents-fiche', component: { template: '<div />' } },
    ],
  })
  await router.push('/agents/retraites')
  await router.isReady()
  const wrapper = mount(RetraitesView, {
    global: { plugins: [PrimeVue, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

describe('RetraitesView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
    vi.mocked(api.fetchPrevision).mockResolvedValue(PREVISION)
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('loads five years by default (retirement forecast D11)', async () => {
    await mountView()
    expect(api.fetchPrevision).toHaveBeenCalledWith({ horizon: 5, unite: null, motif: null })
  })

  it('shows the overdue block first, then the years with their counts (D8, D10)', async () => {
    const wrapper = await mountView()
    const retard = wrapper.get('[data-test="retraites-retard"]')
    expect(retard.text()).toContain('En retard')
    expect(retard.text()).toContain('31/10/2026')
    const annees = wrapper.findAll('[data-test="retraites-annee"]')
    expect(annees.map((a) => a.findAll('h2 span').map((s) => s.text()))).toEqual([
      ['2026', '0 agents'],
      ['2027', '2 agents'],
    ])
    expect(annees[0]!.text()).toContain('Aucun départ prévu.')
    expect(wrapper.get('[data-test="retraites-resume"]').text()).toContain('3 agents sur 2 ans')
  })

  it('shows the marks and notes (D5, D7, D9)', async () => {
    const wrapper = await mountView()
    const rows = wrapper.findAll('[data-test="retraites-ligne"]')
    expect(rows.map((r) => r.text())).toEqual([
      expect.stringContaining('En retard'),
      expect.stringContaining('Dans 3 mois'),
      expect.stringContaining('Dans 12 mois'),
    ])
    expect(rows[2]!.text()).toContain('Carrière suspendue')
    expect(rows[2]!.text()).toContain('Sortie le 30/06/2027')
    expect(rows[1]!.get('a').attributes('href')).toBe('/agents/2')
  })

  it('links the export to the same filters (D13)', async () => {
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="retraites-export"]').attributes('href')).toBe(
      '/api/agents/retraites/export/?horizon=5',
    )
  })

  it('reloads when the horizon changes', async () => {
    const wrapper = await mountView()
    const input = wrapper.get('[data-test="retraites-horizon"] input')
    await input.setValue('10')
    await input.trigger('blur')
    await flushPromises()
    expect(api.fetchPrevision).toHaveBeenLastCalledWith({ horizon: 10, unite: null, motif: null })
  })

  it('shows the server message, such as a missing parameter (D4)', async () => {
    vi.mocked(api.fetchPrevision).mockRejectedValue(
      new ApiError(400, 'Aucune valeur du paramètre « Âge de la retraite » au 03/12/2026.'),
    )
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="retraites-error"]').text()).toContain('Âge de la retraite')
  })
})
