import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/alertes/api/alertes'
import type { Alerte, Execution } from '@/features/alertes/api/alertes'
import { localDate } from '@/shared/utils/dates'

import AlertesView from '../AlertesView.vue'

vi.mock('@/features/alertes/api/alertes', async (original) => ({
  ...(await original<typeof api>()),
  fetchAlertes: vi.fn<typeof api.fetchAlertes>(),
  fetchTypesRecus: vi.fn<typeof api.fetchTypesRecus>(),
  fetchDerniereExecution: vi.fn<typeof api.fetchDerniereExecution>(),
  fetchCompte: vi.fn<typeof api.fetchCompte>(),
  marquerVue: vi.fn<typeof api.marquerVue>(),
  toutMarquerVu: vi.fn<typeof api.toutMarquerVu>(),
}))

const AUJOURDHUI = localDate(new Date())

function alerte(id: number, extra: Partial<Alerte> = {}): Alerte {
  return {
    id,
    type: 1,
    type_nom: "Enfant atteignant la limite d'âge",
    type_code: 'ENFANT_LIMITE_AGE',
    agent: { id: 7, matricule: 'AR/0007/15', nom: 'Ilunga Kabeya' },
    objet_libelle: 'Enfant : Grâce Ilunga, né(e) le 23/12/2001',
    echeance: '2026-12-23',
    jours_restants: 20,
    delai_jours: 30,
    etat: 'ouverte',
    etat_libelle: 'Ouverte',
    ouverte_le: '2026-12-03',
    fermee_le: null,
    nouvelle: false,
    ...extra,
  }
}

function execution(extra: Partial<Execution> = {}): Execution {
  return {
    id: 1,
    jour: AUJOURDHUI,
    debut: `${AUJOURDHUI}T06:00:00+01:00`,
    fin: `${AUJOURDHUI}T06:00:01+01:00`,
    etat: 'reussie',
    etat_libelle: 'Réussi',
    totaux: { ouvertes: 3, echues: 0, resolues: 1 },
    avertissements: [],
    erreur: null,
    ...extra,
  }
}

/** The severity of the run message (the first Message on the page). */
function severite(wrapper: Awaited<ReturnType<typeof mountView>>): string {
  return wrapper.findAllComponents({ name: 'Message' })[0]!.props('severity') as string
}

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/alertes', component: AlertesView },
      { path: '/agents/:id(\\d+)', name: 'agents-fiche', component: { template: '<div />' } },
    ],
  })
  await router.push('/alertes')
  await router.isReady()
  const wrapper = mount(AlertesView, {
    global: { plugins: [PrimeVue, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

describe('AlertesView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    vi.mocked(api.fetchCompte).mockResolvedValue({ nouvelles: 0 })
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.mocked(api.fetchAlertes).mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [
        alerte(1),
        alerte(2, { delai_jours: 90, jours_restants: 75, echeance: '2027-02-16' }),
      ],
    })
    vi.mocked(api.fetchTypesRecus).mockResolvedValue([
      { id: 1, code: 'ENFANT_LIMITE_AGE', nom: "Enfant atteignant la limite d'âge" },
    ])
    vi.mocked(api.fetchDerniereExecution).mockResolvedValue(execution())
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('links an alert about an intern to their page', async () => {
    vi.mocked(api.fetchAlertes).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [alerte(1, { agent: null, stagiaire: { id: 3, nom: 'Kalala Grâce' } })],
    })
    const lien = (await mountView()).get('a.lien')
    expect(lien.attributes('href')).toBe('/stagiaires/3')
    expect(lien.text()).toBe('Stagiaire Kalala Grâce')
  })

  it('loads the open alerts by default (alert engine D17)', async () => {
    await mountView()
    expect(api.fetchAlertes).toHaveBeenCalledWith({ etat: 'ouverte', type: null, page: 1 })
  })

  it('shows each alert with its due date, days left, agent, object and lead time', async () => {
    const wrapper = await mountView()
    const rows = wrapper.findAll('[data-test="alertes"] tbody tr')
    expect(rows).toHaveLength(2)
    const first = rows[0]!.text()
    expect(first).toContain('23/12/2026')
    expect(first).toContain('Dans 20 jours')
    expect(first).toContain('AR/0007/15 Ilunga Kabeya')
    expect(first).toContain('Enfant : Grâce Ilunga')
    expect(first).toContain('30 j')
    expect(rows[0]!.get('a').attributes('href')).toBe('/agents/7')
    expect(rows[1]!.text()).toContain('Dans 75 jours')
  })

  it("shows today's run with its totals", async () => {
    const wrapper = await mountView()
    const calcul = wrapper.get('[data-test="alertes-calcul"]')
    expect(calcul.text()).toContain('3 ouverte(s), 0 échue(s), 1 résolue(s)')
    expect(severite(wrapper)).toBe('secondary')
  })

  it('flags a failed run in red, with the error when the API gives it (D15, D18)', async () => {
    vi.mocked(api.fetchDerniereExecution).mockResolvedValue(
      execution({ etat: 'echouee', etat_libelle: 'Échoué', erreur: 'ValueError: boom' }),
    )
    const wrapper = await mountView()
    const calcul = wrapper.get('[data-test="alertes-calcul"]')
    expect(calcul.text()).toContain('échoué')
    expect(severite(wrapper)).toBe('error')
    expect(wrapper.get('[data-test="alertes-erreur"]').text()).toBe('ValueError: boom')
  })

  it('warns when no run happened today', async () => {
    vi.mocked(api.fetchDerniereExecution).mockResolvedValue(execution({ jour: '2020-01-01' }))
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="alertes-calcul"]').text()).toContain('pas encore aujourd’hui')
  })

  it('shows the closed alerts with their state and closing date', async () => {
    vi.mocked(api.fetchAlertes).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [alerte(3, { etat: 'resolue', etat_libelle: 'Résolue', fermee_le: '2026-12-02' })],
    })
    const wrapper = await mountView()
    const [etat] = wrapper.findAllComponents({ name: 'Select' })
    etat!.vm.$emit('update:modelValue', 'resolue')
    await flushPromises()
    expect(api.fetchAlertes).toHaveBeenLastCalledWith({ etat: 'resolue', type: null, page: 1 })
    const row = wrapper.get('[data-test="alertes"] tbody tr').text()
    expect(row).toContain('Résolue')
    expect(row).toContain('le 02/12/2026')
  })

  it('says when there is nothing to show', async () => {
    vi.mocked(api.fetchAlertes).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    })
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="alertes-vide"]').text()).toBe('Aucune alerte ouverte.')
  })

  describe('seen marks (notifications D6)', () => {
    beforeEach(() => {
      vi.mocked(api.fetchAlertes).mockResolvedValue({
        count: 2,
        next: null,
        previous: null,
        results: [alerte(1, { nouvelle: true }), alerte(2)],
      })
    })

    it('tags the unseen alerts « Nouvelle » with a mark action', async () => {
      const wrapper = await mountView()
      const rows = wrapper.findAll('tbody tr')
      expect(rows[0]!.find('[data-test="alertes-nouvelle"]').text()).toBe('Nouvelle')
      expect(rows[0]!.find('[data-test="alertes-marquer-vue"]').exists()).toBe(true)
      expect(rows[1]!.find('[data-test="alertes-nouvelle"]').exists()).toBe(false)
      expect(rows[1]!.find('[data-test="alertes-marquer-vue"]').exists()).toBe(false)
      expect(wrapper.find('[data-test="alertes-tout-vu"]').exists()).toBe(true)
    })

    it('marks one seen, reloads the rows and refreshes the bell count', async () => {
      vi.mocked(api.marquerVue).mockResolvedValue()
      const wrapper = await mountView()
      vi.mocked(api.fetchAlertes).mockResolvedValue({
        count: 2,
        next: null,
        previous: null,
        results: [alerte(1), alerte(2)],
      })
      await wrapper.find('[data-test="alertes-marquer-vue"]').trigger('click')
      await flushPromises()
      expect(api.marquerVue).toHaveBeenCalledWith(1)
      expect(api.fetchCompte).toHaveBeenCalled()
      expect(wrapper.find('[data-test="alertes-nouvelle"]').exists()).toBe(false)
      expect(wrapper.find('[data-test="alertes-tout-vu"]').exists()).toBe(false)
    })

    it('marks all seen', async () => {
      vi.mocked(api.toutMarquerVu).mockResolvedValue()
      const wrapper = await mountView()
      vi.mocked(api.fetchAlertes).mockResolvedValue({
        count: 2,
        next: null,
        previous: null,
        results: [alerte(1), alerte(2)],
      })
      await wrapper.find('[data-test="alertes-tout-vu"]').trigger('click')
      await flushPromises()
      expect(api.toutMarquerVu).toHaveBeenCalled()
      expect(wrapper.find('[data-test="alertes-nouvelle"]').exists()).toBe(false)
    })

    it('reports a failed mark', async () => {
      vi.mocked(api.marquerVue).mockRejectedValue(new Error('Hors ligne'))
      const wrapper = await mountView()
      await wrapper.find('[data-test="alertes-marquer-vue"]').trigger('click')
      await flushPromises()
      expect(wrapper.find('[data-test="alertes-marquage-error"]').text()).toContain('Hors ligne')
    })
  })
})
