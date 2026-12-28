import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/calcul'
import type { Calcul, CalculAgent, LigneCalcul } from '@/features/paie/api/calcul'
import * as periodesApi from '@/features/paie/api/periodes'
import type { PeriodePaie } from '@/features/paie/api/periodes'
import PaieView from '@/features/paie/views/PaieView.vue'
import { ApiError } from '@/shared/utils/http'

import CalculTable from '../CalculTable.vue'

vi.mock('@/features/paie/api/periodes')
vi.mock('@/features/paie/api/calcul', async (original) => ({
  ...(await original<typeof api>()),
  fetchCalcul: vi.fn<typeof api.fetchCalcul>(),
  fetchCalculAgent: vi.fn<typeof api.fetchCalculAgent>(),
}))
vi.mock('@/features/paie/components/PeriodesTable.vue', () => ({
  default: { template: '<div />' },
}))

globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

const mois = (nom: string, etat: PeriodePaie['etat'], libelle: string) =>
  ({ id: 1, mois: nom, etat, etat_libelle: libelle, chiffres: null }) as PeriodePaie
const CHIFFRES = { agents: 2, total_brut: '1.00', total_retenues: '0.00', net: '1.00' }
const PERIODES = [
  mois('2027-01', 'ouverte', 'Ouverte'),
  mois('2026-12', 'en_cours', 'En cours'),
  mois('2026-11', 'cloturee', 'Clôturée'),
]

const KABEYA: LigneCalcul = {
  agent: 7,
  matricule: 'ARPTC/0011/2022',
  agent_nom: 'Kabeya Olivier',
  grade: 'CB',
  jours_dus: 26,
  jours_absence: 2,
  jours_sans_transport: 0,
  salaire_base: '1898.46',
  prime_anciennete: '67.08',
  prime_interim: '0.00',
  heures_sup: '0.00',
  allocations: '70.00',
  prime_scolarite: '0.00',
  autres_gains: '0.00',
  total_brut: '2035.54',
  logement: '281.54',
  transport: '113.85',
  transport_retenu: '0.00',
  autres_avantages: '0.00',
  retenue: '84.62',
  prestation: '1927.69',
  cnss_en_attente: false,
  retenue_decision: '0.00',
  autres_retenues: '0.00',
  rattrapage_cnss: '0.00',
  total_retenues: '430.00',
  net: '2000.93',
  problemes: [],
}
const NGOY: LigneCalcul = {
  ...KABEYA,
  agent: 8,
  matricule: 'ARPTC/0012/2022',
  agent_nom: 'Ngoy Béatrice',
  grade: null,
  jours_absence: 0,
  salaire_base: null,
  prime_anciennete: null,
  prime_interim: null,
  heures_sup: null,
  allocations: null,
  prime_scolarite: null,
  autres_gains: null,
  total_brut: null,
  logement: null,
  transport: null,
  transport_retenu: null,
  autres_avantages: null,
  retenue: null,
  prestation: null,
  cnss_en_attente: true,
  retenue_decision: null,
  autres_retenues: null,
  rattrapage_cnss: null,
  total_retenues: null,
  net: null,
  problemes: ['Aucun classement au 01/12/2026.'],
}
const CALCUL: Calcul = {
  mois: '2026-12',
  etat: 'en_cours',
  enregistre: null,
  scolarite: false,
  source: 'valide',
  corrections: 0,
  heures_sans_service: [],
  saisies_sans_service: [],
  agents: [KABEYA, NGOY],
  problemes: 1,
  total: {
    salaire_base: '1898.46',
    prime_anciennete: '67.08',
    prime_interim: '0.00',
    heures_sup: '0.00',
    allocations: '70.00',
    prime_scolarite: '0.00',
    autres_gains: '0.00',
    total_brut: '2035.54',
    logement: '281.54',
    transport: '113.85',
    transport_retenu: '0.00',
    autres_avantages: '0.00',
    retenue: '84.62',
    prestation: '1927.69',
    retenue_decision: '0.00',
    autres_retenues: '0.00',
    rattrapage_cnss: '0.00',
    total_retenues: '430.00',
    net: '2000.93',
  },
  affiliations_en_attente: 1,
  retenues: [
    { code: 'CNSS', libelle: 'Cotisation CNSS', montant: '91.67' },
    { code: 'IPR', libelle: 'Impôt professionnel', montant: '217.04' },
  ],
  patronales: [{ code: 'CNSS-P', libelle: 'CNSS, part patronale', montant: null }],
  elements: [],
}
const PERIODE = {
  du: '2026-12-01',
  au: '2026-12-15',
  grades: ['CB'],
  salaire_mensuel: '780.00',
  anciennete_annuelle: '6.50',
  montant_enfant: '20.00',
  montant_epouse: '30.00',
  famille_mensuelle: '70.00',
  logement_mensuel: '260.00',
  transport_mensuel: '130.00',
  jours_service: 13,
  jours_dus: 13,
  jours_absence: 2,
  jours_sans_transport: 0,
  salaire_base: '390.00',
  prime_anciennete: '26.00',
  allocations: '35.00',
  logement: '130.00',
  transport: '65.00',
  transport_retenu: '0.00',
  retenue: '70.00',
}
const COTISATION = {
  code: 'CNSS',
  libelle: 'Cotisation CNSS',
  base: '1833.45',
  taux: '5.00',
  montant: '91.67',
  en_attente: false,
}
const DETAIL: CalculAgent = {
  ...KABEYA,
  base: 26,
  annees: 8,
  famille: { au: '2026-12-01', enfants: 2, epouse: true },
  scolarite: null,
  numero_cnss: '01-234',
  base_cotisations: '1833.45',
  retenues: [COTISATION],
  patronales: [
    { ...COTISATION, code: 'CNSS-P', libelle: 'Part patronale', taux: null, montant: null },
  ],
  elements: [],
  rattrapages: [],
  rattrapages_reportes: [],
  source: 'valide',
  taux_horaire: null,
  heures: [],
  interims: [],
  decisions: [],
  corrections: [],
  jours_service: 27,
  periodes: [PERIODE, { ...PERIODE, du: '2026-12-16', au: '2026-12-31', jours_absence: 0 }],
  absences: [
    {
      type_nom: 'Absence injustifiée',
      effet_paie: 'non_remuneree',
      effet: 'Non rémunérée',
      du: '2026-12-03',
      au: '2026-12-04',
      jours: 2,
    },
  ],
}

// PrimeVue's Select and paginator ask for it.
window.matchMedia ??= (query: string) =>
  ({
    matches: false,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  }) as unknown as MediaQueryList

/** The narrow no-break spaces of French numbers, as plain ones. */
const lisible = (texte: string) => texte.replace(/[  ]/g, ' ')

async function mountTable(moisDemande: string | null = null) {
  const vide = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: vide },
      { path: '/agents/absences-paie', name: 'agents-absences-paie', component: vide },
    ],
  })
  const wrapper = mount(CalculTable, {
    props: { moisDemande },
    global: { plugins: [PrimeVue, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

type Wrapper = Awaited<ReturnType<typeof mountTable>>
const texteDe = (w: Wrapper, nom: string) => lisible(w.get(`[data-test="${nom}"]`).text())
const lignes = (w: Wrapper) => w.findAll('[data-test="calcul"] tbody tr').map((r) => r.text())

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue(PERIODES)
  vi.mocked(api.fetchCalcul).mockResolvedValue(CALCUL)
  vi.mocked(api.fetchCalculAgent).mockResolvedValue(DETAIL)
})

describe('CalculTable', () => {
  it('opens on the month in progress, a simulation, and offers the closed ones', async () => {
    const wrapper = await mountTable()
    expect(api.fetchCalcul).toHaveBeenCalledWith('2026-12')
    const options = wrapper.getComponent(Select).props('options') as { value: string }[]
    expect(options.map((o) => o.value)).toEqual(['2027-01', '2026-12', '2026-11'])
    expect(texteDe(wrapper, 'calcul-nature')).toContain('Simulation du jour, non enregistrée')
  })

  it('opens on the month asked for, and says when and how its figures were saved', async () => {
    vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([
      PERIODES[1]!,
      { ...PERIODES[2]!, chiffres: CHIFFRES },
    ])
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      enregistre: { le: '2026-11-28T12:00:00Z', statut: 'validee', statut_libelle: 'Validée' },
    })
    const wrapper = await mountTable('2026-11')
    expect(api.fetchCalcul).toHaveBeenCalledExactlyOnceWith('2026-11')
    const nature = texteDe(wrapper, 'calcul-nature')
    expect(nature).toContain('Chiffres enregistrés le 28/11/2026')
    expect(nature).toContain('(validée)')
    expect(nature).not.toContain('Simulation')
    expect(lignes(wrapper)).toHaveLength(2)
  })

  it('offers the payslips of a saved month, and none of a simulation', async () => {
    let wrapper = await mountTable()
    expect(wrapper.find('[data-test="bulletins"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="bulletin-agent"]').exists()).toBe(false)
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      enregistre: { le: '2026-11-28T12:00:00Z', statut: 'soumise', statut_libelle: 'Soumise' },
    })
    wrapper = await mountTable()
    expect(wrapper.find('[data-test="bulletins"]').exists()).toBe(true)
    expect(wrapper.findAll('[data-test="calcul"] [data-test="bulletin-agent"]')).toHaveLength(2)
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    expect(
      wrapper.get('[data-test="calcul-dialog"]').find('[data-test="bulletin-agent"]').exists(),
    ).toBe(true)
  })

  it('says when a closed month has no figures', async () => {
    const wrapper = await mountTable('2026-11')
    expect(api.fetchCalcul).not.toHaveBeenCalled()
    expect(texteDe(wrapper, 'calcul-sans-chiffres')).toContain("il n'en a pas")
    expect(wrapper.find('[data-test="calcul"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-error"]').exists()).toBe(false)
  })

  it('lists the agents, the totals and who is left out', async () => {
    const wrapper = await mountTable()
    expect(lisible(lignes(wrapper)[0]!)).toContain('2 000,93')
    expect(lignes(wrapper)[1]).toContain('À compléter')
    expect(wrapper.get('[data-test="calcul-a-completer"]').attributes('title')).toBe(
      'Aucun classement au 01/12/2026.',
    )
    expect(texteDe(wrapper, 'total-salaire_base')).toBe('1 898,46 USD')
    expect(lisible(lignes(wrapper)[0]!)).toContain('67,08')
    expect(lisible(lignes(wrapper)[0]!)).toContain('2 035,54')
    expect(texteDe(wrapper, 'total-prime_anciennete')).toBe('67,08 USD')
    expect(texteDe(wrapper, 'total-total_brut')).toBe('2 035,54 USD')
    expect(texteDe(wrapper, 'calcul-note')).toContain('heures supplémentaires')
    expect(texteDe(wrapper, 'calcul-nombre')).toBe('1 agent à compléter')
    expect(wrapper.find('[data-test="calcul-hors-total"]').exists()).toBe(true)
  })

  it('searches without accents and filters on the agents to complete', async () => {
    const wrapper = await mountTable()
    await wrapper.get('[data-test="calcul-search"]').setValue('beatrice ngoy')
    expect(lignes(wrapper)).toHaveLength(1)
    await wrapper.get('[data-test="calcul-search"]').setValue('0011')
    expect(lignes(wrapper)[0]).toContain('Kabeya')
    await wrapper.get('[data-test="calcul-filtre"] input').setValue(true)
    expect(lignes(wrapper)[0]).toContain('Aucun agent ne correspond')
    await wrapper.get('[data-test="calcul-search"]').setValue('')
    expect(lignes(wrapper)).toHaveLength(1)
    expect(lignes(wrapper)[0]).toContain('Ngoy')
  })

  it('shows how an agent’s amounts are reached', async () => {
    const wrapper = await mountTable()
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    expect(api.fetchCalculAgent).toHaveBeenCalledWith(7, '2026-12')
    const periodes = wrapper.findAll('[data-test="calcul-periode"]').map((p) => lisible(p.text()))
    expect(periodes).toHaveLength(2)
    expect(periodes[0]).toContain('13 / 26')
    expect(periodes[0]).toContain('Retenue pour absence')
    expect(periodes[0]).toContain('910,00')
    expect(periodes[1]).not.toContain('Retenue pour absence')
    expect(texteDe(wrapper, 'calcul-prestation')).toContain('1 927,69 USD')
    expect(texteDe(wrapper, 'calcul-absence')).toContain('2 jours (non rémunérée)')
  })

  it('shows the years and the bonus, and no line without a completed year', async () => {
    let wrapper = await mountTable()
    const ouvrir = async () => {
      await wrapper.get('[data-test="calcul-voir"]').trigger('click')
      await flushPromises()
      return texteDe(wrapper, 'calcul-dialog')
    }
    expect(await ouvrir()).toContain('ancienneté au 01/12/2026 : 8 ans')
    const ligne = texteDe(wrapper, 'calcul-anciennete')
    for (const attendu of ['6,50 × 8 ans', '52,00', '13 / 26', '26,00']) {
      expect(ligne).toContain(attendu)
    }
    expect(texteDe(wrapper, 'calcul-brut')).toContain('2 035,54 USD')
    wrapper.unmount()

    vi.mocked(api.fetchCalculAgent).mockResolvedValue({ ...DETAIL, annees: 0 })
    wrapper = await mountTable()
    expect(await ouvrir()).toContain("moins d'un an")
    expect(wrapper.find('[data-test="calcul-anciennete"]').exists()).toBe(false)
  })

  it('gives the reasons instead of amounts', async () => {
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      ...NGOY,
      periodes: [],
      absences: [],
    })
    const wrapper = await mountTable()
    await wrapper.findAll('[data-test="calcul-voir"]')[1]!.trigger('click')
    await flushPromises()
    expect(texteDe(wrapper, 'calcul-problemes')).toBe('Aucun classement au 01/12/2026.')
    expect(wrapper.find('[data-test="calcul-prestation"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-net"]').exists()).toBe(false)
  })

  it('shows the housing, the transport paid and what sickness withholds', async () => {
    let wrapper = await mountTable()
    expect(texteDe(wrapper, 'total-logement')).toBe('281,54 USD')
    expect(texteDe(wrapper, 'calcul-avantages-ligne')).toBe('395,39')
    expect(texteDe(wrapper, 'calcul-injustifie')).toBe('dont 2 injustifiés')
    expect(wrapper.find('[data-test="calcul-transport-retenu"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-maladie"]').exists()).toBe(false)
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    expect(texteDe(wrapper, 'calcul-logement')).toContain('130,00')
    expect(wrapper.find('[data-test="calcul-sans-transport"]').exists()).toBe(false)
    wrapper.unmount()

    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      agents: [
        { ...KABEYA, jours_sans_transport: 5, transport: '105.00', transport_retenu: '25.00' },
      ],
    })
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      periodes: [
        { ...PERIODE, jours_sans_transport: 5, transport: '40.00', transport_retenu: '25.00' },
      ],
    })
    wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-note')).not.toContain('en entier')
    expect(texteDe(wrapper, 'calcul-maladie')).toBe('dont 5 maladie ou maternité')
    expect(texteDe(wrapper, 'calcul-transport-retenu')).toBe('transport : 25,00 retenu')
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    expect(texteDe(wrapper, 'calcul-sans-transport')).toBe(
      '5 jours de maladie ou maternité : 25,00 retenu',
    )
    expect(texteDe(wrapper, 'calcul-periode')).toContain('8 / 26')
  })

  it('shows the family allowances, and the school bonus in its month only', async () => {
    let wrapper = await mountTable()
    expect(texteDe(wrapper, 'total-allocations')).toBe('70,00 USD')
    expect(wrapper.find('[data-test="total-prime_scolarite"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-scolarite"]').exists()).toBe(false)
    expect(wrapper.findAll('[data-test="calcul-grade"]').map((g) => g.text())).toEqual([
      'CB',
      'sans grade',
    ])
    const ouvrir = async () => {
      await wrapper.get('[data-test="calcul-voir"]').trigger('click')
      await flushPromises()
    }
    await ouvrir()
    expect(texteDe(wrapper, 'calcul-famille')).toBe('famille au 01/12/2026 : 2 enfants et épouse')
    const ligne = texteDe(wrapper, 'calcul-allocations')
    for (const attendu of ['2 × 20,00 + 30,00', '70,00', '13 / 26', '35,00']) {
      expect(ligne).toContain(attendu)
    }
    expect(wrapper.find('[data-test="calcul-scolarite-detail"]').exists()).toBe(false)
    wrapper.unmount()

    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      scolarite: true,
      agents: [{ ...KABEYA, prime_scolarite: '240.00' }, NGOY],
      total: { ...CALCUL.total, prime_scolarite: '240.00' },
    })
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      prime_scolarite: '240.00',
      scolarite: { enfants: 2, montant: '120.00', grade: 'CB' },
    })
    wrapper = await mountTable()
    expect(texteDe(wrapper, 'total-prime_scolarite')).toBe('240,00 USD')
    expect(texteDe(wrapper, 'calcul-scolarite')).toBe('+ 240,00 scolarité')
    await ouvrir()
    const prime = texteDe(wrapper, 'calcul-scolarite-detail')
    for (const attendu of ['2 enfants × 120,00', 'grade CB', '240,00 USD']) {
      expect(prime).toContain(attendu)
    }
    wrapper.unmount()

    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      prime_scolarite: '0.00',
      famille: { au: '2026-12-01', enfants: 0, epouse: false },
      scolarite: { enfants: 0, montant: '0.00', grade: null },
    })
    wrapper = await mountTable()
    await ouvrir()
    expect(texteDe(wrapper, 'calcul-famille')).toContain('aucun dépendant')
    expect(wrapper.find('[data-test="calcul-allocations"]').exists()).toBe(false)
    expect(texteDe(wrapper, 'calcul-scolarite-detail')).toContain('aucun enfant à charge')
  })

  it('shows the deductions, the net pay and the pending affiliations', async () => {
    let wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-retenue-absence')).toBe('dont 84,62 absence')
    expect(texteDe(wrapper, 'total-CNSS')).toBe('91,67 USD')
    expect(texteDe(wrapper, 'total-total_retenues')).toBe('430,00 USD')
    expect(texteDe(wrapper, 'total-net')).toBe('2 000,93 USD')
    expect(texteDe(wrapper, 'total-CNSS-P')).toBe('taux à renseigner')
    expect(texteDe(wrapper, 'calcul-nombre-cnss')).toBe('1 sans numéro CNSS')
    await wrapper.get('[data-test="calcul-filtre-cnss"] input').setValue(true)
    expect(lignes(wrapper)).toHaveLength(1)
    expect(lignes(wrapper)[0]).toContain('Ngoy')
    await wrapper.get('[data-test="calcul-filtre-cnss"] input').setValue(false)

    const ouvrir = async () => {
      await wrapper.get('[data-test="calcul-voir"]').trigger('click')
      await flushPromises()
    }
    await ouvrir()
    expect(texteDe(wrapper, 'calcul-cnss')).toBe('CNSS 01-234')
    for (const attendu of ['1 833,45', '5 %', '91,67']) {
      expect(texteDe(wrapper, 'calcul-cotisation')).toContain(attendu)
    }
    expect(texteDe(wrapper, 'calcul-retenue')).toContain('84,62')
    expect(texteDe(wrapper, 'calcul-avantages')).toBe('395,39 USD')
    expect(texteDe(wrapper, 'calcul-total-retenues')).toContain('430,00 USD')
    expect(texteDe(wrapper, 'calcul-net')).toContain('2 000,93 USD')
    expect(texteDe(wrapper, 'calcul-patronale')).toContain('taux à renseigner')
    wrapper.unmount()

    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      numero_cnss: '',
      retenues: [{ ...COTISATION, montant: '0.00', en_attente: true }],
      patronales: [{ ...COTISATION, taux: '13.00', montant: '238.35' }],
    })
    wrapper = await mountTable()
    await ouvrir()
    expect(texteDe(wrapper, 'calcul-cnss')).toBe('affiliation à la CNSS en cours')
    expect(texteDe(wrapper, 'calcul-cotisation')).toContain('nulle tant que')
    for (const attendu of ['13 % de 1 833,45', '238,35 USD']) {
      expect(texteDe(wrapper, 'calcul-patronale')).toContain(attendu)
    }
  })

  it('shows the CNSS of past months withheld now, and what waits', async () => {
    const mois = (nom: string) => ({
      mois: nom,
      libelle: 'Cotisation CNSS',
      base: '780.00',
      taux: '5.00',
      montant: '39.00',
    })
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      agents: [{ ...KABEYA, rattrapage_cnss: '39.00' }],
      total: { ...CALCUL.total, rattrapage_cnss: '39.00' },
    })
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      rattrapages: [mois('2026-09')],
      rattrapages_reportes: [mois('2026-10'), mois('2026-11')],
    })
    let wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-rattrapage')).toBe('dont 39,00 CNSS passée')
    expect(texteDe(wrapper, 'total-rattrapage_cnss')).toBe('39,00 USD')
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    for (const attendu of ['Cotisation CNSS, septembre 2026', '780,00', '5 %', '39,00'])
      expect(texteDe(wrapper, 'calcul-rattrapage-ligne')).toContain(attendu)
    expect(texteDe(wrapper, 'calcul-rattrapage-reporte')).toContain('2 mois passés (78,00 USD)')
    wrapper.unmount()

    vi.mocked(api.fetchCalcul).mockResolvedValue(CALCUL)
    wrapper = await mountTable()
    expect(wrapper.find('[data-test="total-rattrapage_cnss"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-rattrapage"]').exists()).toBe(false)
  })

  it('says where the absences and the overtime come from', async () => {
    let wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-source')).toContain('relevé validé')
    expect(texteDe(wrapper, 'calcul-source')).not.toContain('corrige')
    expect(wrapper.find('[data-test="calcul-lien-releve"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-sans-service"]').exists()).toBe(false)
    wrapper.unmount()

    useAuthStore().user = { permissions: ['agents.view_absences_paie'] } as never
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      source: 'provisoire',
      corrections: 2,
      heures_sans_service: [
        { agent: 9, matricule: 'ARPTC/0013/2022', agent_nom: 'Ilunga Rose', minutes: 150 },
      ],
    })
    wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-source')).toContain('provisoires')
    expect(texteDe(wrapper, 'calcul-source')).toContain('pour 2 agents')
    expect(wrapper.get('[data-test="calcul-lien-releve"]').attributes('href')).toBe(
      '/agents/absences-paie?mois=2026-12',
    )
    expect(texteDe(wrapper, 'calcul-sans-service')).toContain(
      'Ilunga Rose (ARPTC/0013/2022), 2 h 30',
    )
    wrapper.unmount()

    vi.mocked(api.fetchCalcul).mockResolvedValue({ ...CALCUL, source: 'anterieur' })
    wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-source')).toContain('précède le premier relevé')
  })

  it('shows the overtime, the interims and the deductions by decision', async () => {
    let wrapper = await mountTable()
    for (const nom of ['calcul-interim', 'calcul-heures', 'calcul-retenue-decision']) {
      expect(wrapper.find(`[data-test="${nom}"]`).exists()).toBe(false)
    }
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    for (const nom of ['interims', 'heures-detail', 'decision', 'correction']) {
      expect(wrapper.find(`[data-test="calcul-${nom}"]`).exists()).toBe(false)
    }
    expect(texteDe(wrapper, 'calcul-brut')).not.toContain('intérim')
    wrapper.unmount()

    const variables = { prime_interim: '65.00', heures_sup: '15.75', retenue_decision: '78.00' }
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      agents: [{ ...KABEYA, ...variables }, NGOY],
      total: { ...CALCUL.total, ...variables },
    })
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      ...variables,
      taux_horaire: '3.7512',
      heures: [{ tranche: 'Nuit', minutes: 90, majoration: 60, montant: '15.75' }],
      interims: [
        { du: '2026-12-16', au: '2026-12-31', mensuel: '130.00', jours: 13, montant: '65.00' },
      ],
      decisions: [
        {
          du: '2026-12-01',
          au: '2027-01-31',
          taux: 10,
          jours: 26,
          montant: '78.00',
          reduite: true,
        },
      ],
      corrections: [
        {
          mois: '2026-11',
          jours: [{ effet: 'Non rémunérée', jours: 3 }],
          heures: [{ tranche: 'Jour ouvrable', minutes: -90 }],
        },
      ],
    })
    wrapper = await mountTable()
    expect(lisible(lignes(wrapper)[0]!)).toContain('80,75')
    expect(texteDe(wrapper, 'calcul-interim')).toBe('65,00 intérim')
    expect(texteDe(wrapper, 'calcul-heures')).toBe('15,75 h. sup.')
    expect(texteDe(wrapper, 'calcul-retenue-decision')).toBe('dont 78,00 décision')
    expect(texteDe(wrapper, 'total-prime_interim')).toBe('65,00 USD')
    expect(texteDe(wrapper, 'total-heures_sup')).toBe('15,75 USD')
    expect(texteDe(wrapper, 'total-retenue_decision')).toBe('78,00 USD')

    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    for (const [nom, attendus] of Object.entries({
      'calcul-taux-horaire': ["3,7512 USD l'heure"],
      'calcul-heures-detail': ['Nuit', '1 h 30', '+ 60 %', '15,75'],
      'calcul-interims': ['Du 16/12/2026 au 31/12/2026', '130,00', '13 / 26', '65,00'],
      'calcul-decision': ['26 jours', '10 %', '78,00', 'réduite'],
      'calcul-correction': ['+ 3 jours (non rémunérée)', '− 1 h 30 (jour ouvrable)'],
      'calcul-brut': ['intérim + heures supplémentaires'],
    })) {
      for (const attendu of attendus) expect(texteDe(wrapper, nom)).toContain(attendu)
    }
  })

  it('shows the adjustments of the closed months and what is left to withhold', async () => {
    let wrapper = await mountTable()
    for (const nom of [
      'total-total_rappels',
      'calcul-rappels',
      'calcul-rappel',
      'calcul-trop-percu',
    ])
      expect(wrapper.find(`[data-test="${nom}"]`).exists()).toBe(false)
    expect(wrapper.find('[data-test="calcul-rappels-sans-paie"]').exists()).toBe(false)
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    for (const nom of ['rappel-mois', 'rappels-gain', 'rappels-retenue', 'trop-percu-detail'])
      expect(wrapper.find(`[data-test="calcul-${nom}"]`).exists()).toBe(false)
    wrapper.unmount()

    const montants = { total_rappels: '-158.20', retenue_trop_percu: '-58.20' }
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      corrections: 1,
      rappels: 1,
      rappels_sans_paie: [
        {
          agent: 9,
          matricule: 'ARPTC/0013/2022',
          agent_nom: 'Parti Jean',
          mois: ['2026-11'],
          net: '-1021.80',
          problemes: [],
        },
      ],
      agents: [{ ...KABEYA, ...montants }],
      total: { ...CALCUL.total, ...montants },
    })
    const ligne = { base: null, taux: null, en_attente: false }
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      ...montants,
      rappels: [
        {
          mois: '2026-11',
          net: '-158.20',
          lignes: [
            { ...ligne, code: 'SAL', libelle: 'Salaire', nature: 'gain', montant: '-169.20' },
            {
              code: 'CNSS',
              libelle: 'Cotisation CNSS',
              nature: 'retenue',
              montant: '-11.00',
              base: '-220.00',
              taux: '5.00',
              en_attente: false,
            },
            {
              ...ligne,
              code: 'CNSS',
              libelle: 'Part patronale',
              nature: 'cotisation_patronale',
              montant: '-28.60',
            },
          ],
          causes: [{ code: 'grade', libelle: 'Grade', detail: 'Grade CC → CB', anomalie: true }],
        },
      ],
      trop_percu: { avant: '0.00', repris: '0.00', reporte: '58.20', reste: '58.20' },
    })
    wrapper = await mountTable()
    for (const [nom, attendu] of Object.entries({
      'total-total_rappels': '−158,20 USD',
      'calcul-rappels': 'pour 1 agent.',
      'calcul-source': 'réglée en rappels',
      'calcul-rappels-sans-paie': 'Parti Jean (ARPTC/0013/2022), −1 021,80 USD, novembre 2026',
      'calcul-rappel': 'dont −158,20 rappels',
      'calcul-trop-percu': 'dont −58,20 trop-perçu',
    }))
      expect(texteDe(wrapper, nom)).toContain(attendu)

    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    for (const [nom, attendus] of Object.entries({
      'calcul-rappels-gain': ['−169,20'],
      'calcul-brut': ['+ rappels'],
      'calcul-rappels-retenue': ['−11,00'],
      'calcul-trop-percu-detail': ['58,20 USD à retenir', '−58,20'],
      'calcul-rappel-mois': [
        'Rappel, novembre 2026',
        '−158,20 USD',
        'Grade CC → CB (à justifier',
        '5 % de -220,00',
        '+11,00',
        "−28,60 à la charge de l'ARPTC",
      ],
    }))
      for (const attendu of attendus) expect(texteDe(wrapper, nom)).toContain(attendu)
  })

  it('shows the instalments of the loans and what is left', async () => {
    const pret = {
      pret: 1,
      libelle: 'Remboursement de prêt',
      total: '1200.00',
      du: '100.00',
      montant: '100.00',
      reste: '800.00',
      suspendu: false,
      reduite: false,
    }
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      total: { ...CALCUL.total, retenue_prets: '140.00' },
      agents: [{ ...KABEYA, retenue_prets: '140.00' }],
    })
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      prets: [
        pret,
        { ...pret, pret: 2, montant: '40.00', reste: '360.00', reduite: true },
        { ...pret, pret: 3, montant: '0.00', suspendu: true },
        { ...pret, pret: 4, reste: '0.00' },
      ],
    })
    const wrapper = await mountTable()
    expect(texteDe(wrapper, 'total-retenue_prets')).toContain('140,00 USD')
    expect(texteDe(wrapper, 'calcul-prets')).toContain('dont 140,00 prêts et avances')
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    const lignes = wrapper.findAll('[data-test="calcul-pret"]').map((l) => lisible(l.text()))
    expect(lignes[0]).toContain('il reste 800,00 USD')
    expect(lignes[1]).toContain('au lieu de 100,00, limite du net à payer ; il reste 360,00 USD')
    expect(lignes[2]).toContain('retenue suspendue ce mois')
    expect(lignes[3]).toContain('dernière retenue')
  })

  it('shows a final settlement', async () => {
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      decomptes: 1,
      total: { ...CALCUL.total, total_decompte: '360.00' },
      agents: [{ ...KABEYA, total_decompte: '360.00' }],
    })
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      elements: [
        {
          code: 'IND-CGE',
          libelle: 'Indemnité de congé non pris',
          nature: 'gain',
          montant: '360.00',
          du: null,
          au: null,
          jours: null,
          mensuel: '780.00',
          base: null,
          taux: null,
          quantite: '12.00',
          taux_unitaire: null,
          motif: '',
          decompte: true,
        },
      ],
      prets: [
        {
          pret: 1,
          libelle: 'Prêt',
          total: '1200.00',
          du: '1100.00',
          montant: '600.00',
          reste: '500.00',
          suspendu: false,
          reduite: true,
          solde: true,
        },
      ],
      trop_percu: { avant: '80.00', repris: '20.00', reporte: '0.00', reste: '60.00' },
      decompte: { decompte: 3, sortie: '2026-12-10', reste_du: '560.00' },
    })
    const wrapper = await mountTable()
    expect(texteDe(wrapper, 'total-total_decompte')).toContain('360,00 USD')
    expect(texteDe(wrapper, 'calcul-decompte')).toContain('360,00 décompte final')
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    const detail = lisible(wrapper.get('[data-test="calcul-dialog"]').text())
    expect(detail).toContain("L'agent doit encore 560,00 USD après cette paie.")
    expect(detail).toContain('780,00 par mois, 12 / 26 jours de congé')
    expect(detail).toContain('soldé autant que possible, il reste 500,00 USD')
    expect(detail).toContain("l'agent doit encore 60,00 USD")
  })

  it('shows the items added by Rémunération', async () => {
    const ligne: LigneCalcul = {
      ...KABEYA,
      prime_interim: '130.00',
      autres_gains: '60.00',
      autres_avantages: '50.00',
      autres_retenues: '200.00',
    }
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      agents: [ligne],
      elements: [
        { code: 'FON', libelle: 'Prime de fonction', nature: 'gain', montant: '60.00' },
        { code: 'AVA', libelle: 'Avance sur salaire', nature: 'retenue', montant: '200.00' },
        { code: 'PV', libelle: 'Part', nature: 'cotisation_patronale', montant: null },
      ],
      saisies_sans_service: [
        {
          agent: 9,
          matricule: 'ARPTC/0013/2022',
          agent_nom: 'Parti Jean',
          rubrique: 'Prime de fonction',
          montant: '10.00',
        },
      ],
    })
    const element: api.ElementCalcul = {
      code: 'FON',
      libelle: 'Prime de fonction',
      nature: 'gain',
      du: '2026-12-01',
      au: '2026-12-31',
      jours: 26,
      mensuel: '60.00',
      base: null,
      taux: null,
      quantite: null,
      taux_unitaire: null,
      motif: '',
      montant: '60.00',
    }
    const vide = { du: null, au: null, jours: null, mensuel: null }
    vi.mocked(api.fetchCalculAgent).mockResolvedValue({
      ...DETAIL,
      ...ligne,
      elements: [
        element,
        { ...element, ...vide, nature: 'avantage_legal', base: '1000.00', taux: '5.00' },
        {
          ...element,
          ...vide,
          nature: 'retenue',
          quantite: '1.50',
          taux_unitaire: '3.35',
          motif: 'Casse',
          montant: '5.03',
        },
        { ...element, ...vide, nature: 'cotisation_patronale', montant: null },
      ],
    })
    const wrapper = await mountTable()
    expect(lisible(lignes(wrapper)[0]!)).toContain('190,00')
    expect(texteDe(wrapper, 'calcul-autres-gains')).toBe('60,00 autres')
    expect(texteDe(wrapper, 'calcul-avantages-ligne')).toBe('445,39')
    expect(texteDe(wrapper, 'calcul-autres-avantages')).toBe('dont 50,00 autres')
    expect(texteDe(wrapper, 'calcul-autres-retenues')).toBe('dont 200,00 autres')
    expect(texteDe(wrapper, 'total-AVA')).toBe('200,00 USD')
    expect(texteDe(wrapper, 'total-PV')).toBe('montant à renseigner')
    expect(texteDe(wrapper, 'calcul-saisies-sans-service')).toContain(
      'Parti Jean (ARPTC/0013/2022), Prime de fonction, 10,00 USD.',
    )
    await wrapper.get('[data-test="calcul-voir"]').trigger('click')
    await flushPromises()
    expect(texteDe(wrapper, 'calcul-element-gain')).toContain(
      '60,00 par mois, 26 / 26 jours, du 01/12/2026 au 31/12/2026',
    )
    expect(texteDe(wrapper, 'calcul-element-avantage')).toContain('5 % de 1 000,00')
    expect(texteDe(wrapper, 'calcul-element-retenue')).toContain('1,5 × 3,35 · Casse')
    expect(texteDe(wrapper, 'calcul-element-patronale')).toContain('montant à renseigner')
    expect(texteDe(wrapper, 'calcul-brut')).toContain('autres gains')
    expect(texteDe(wrapper, 'calcul-net')).toContain('+ autres avantages')
  })

  it('keeps the last month chosen when an earlier answer comes late', async () => {
    let finir: (c: Calcul) => void = () => {}
    vi.mocked(api.fetchCalcul).mockReturnValueOnce(new Promise((ok) => (finir = ok)))
    const wrapper = await mountTable()
    vi.mocked(api.fetchCalcul).mockResolvedValue({ ...CALCUL, agents: [NGOY] })
    wrapper.getComponent(Select).vm.$emit('update:modelValue', '2027-01')
    await flushPromises()
    finir(CALCUL)
    await flushPromises()
    expect(lignes(wrapper)).toHaveLength(1)
    expect(lignes(wrapper)[0]).toContain('Ngoy')
  })

  it('has nothing to show without an open month, and shows a refusal', async () => {
    vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([])
    let wrapper = await mountTable()
    expect(wrapper.find('[data-test="calcul-vide"]').exists()).toBe(true)
    expect(api.fetchCalcul).not.toHaveBeenCalled()
    wrapper.unmount()

    vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue(PERIODES)
    vi.mocked(api.fetchCalcul).mockRejectedValue(
      new ApiError(400, 'Refusé', { mois: ['Ce mois est clôturé.'] }),
    )
    wrapper = await mountTable()
    expect(texteDe(wrapper, 'calcul-error')).toContain('Ce mois est clôturé.')
  })

  it('names what the official payroll may owe, which SyRH does not pay', async () => {
    const du = { agent: 9, matricule: 'ARPTC/0013/2022', agent_nom: 'Kasa Jean', mois: '2026-12' }
    vi.mocked(api.fetchCalcul).mockResolvedValue({
      ...CALCUL,
      rappels_double_paie: [
        { ...du, net: '158.20', problemes: [] },
        { ...du, mois: '2026-11', net: null, problemes: ['Grade manquant'] },
      ],
    })
    const wrapper = await mountTable()
    const texte = wrapper
      .get('[data-test="rappels-double"]')
      .text()
      .replace(/[\u202f\u00a0]/g, ' ')
    expect(texte).toContain('Kasa Jean (ARPTC/0013/2022), décembre 2026, +158,20 USD')
    expect(texte).toContain('novembre 2026, à compléter')
    expect(texte).toContain('« Éléments du mois »')
  })

  it('has its tab only with its right', async () => {
    for (const permissions of [[], ['paie.view_calcul']]) {
      useAuthStore().user = { permissions } as never
      const router = createRouter({ history: createMemoryHistory(), routes: [] })
      const wrapper = mount(PaieView, { global: { plugins: [PrimeVue, router] } })
      expect(wrapper.find('[data-test="tab-calcul"]').exists()).toBe(permissions.length > 0)
      wrapper.unmount()
    }
  })
})
