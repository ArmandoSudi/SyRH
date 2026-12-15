import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'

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
  ({ id: 1, mois: nom, etat, etat_libelle: libelle }) as PeriodePaie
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
  allocations: '70.00',
  prime_scolarite: '0.00',
  total_brut: '2035.54',
  logement: '281.54',
  transport: '113.85',
  transport_retenu: '0.00',
  retenue: '84.62',
  prestation: '1927.69',
  cnss_en_attente: false,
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
  allocations: null,
  prime_scolarite: null,
  total_brut: null,
  logement: null,
  transport: null,
  transport_retenu: null,
  retenue: null,
  prestation: null,
  cnss_en_attente: true,
  total_retenues: null,
  net: null,
  problemes: ['Aucun classement au 01/12/2026.'],
}
const CALCUL: Calcul = {
  mois: '2026-12',
  etat: 'en_cours',
  scolarite: false,
  agents: [KABEYA, NGOY],
  problemes: 1,
  total: {
    salaire_base: '1898.46',
    prime_anciennete: '67.08',
    allocations: '70.00',
    prime_scolarite: '0.00',
    total_brut: '2035.54',
    logement: '281.54',
    transport: '113.85',
    transport_retenu: '0.00',
    retenue: '84.62',
    prestation: '1927.69',
    total_retenues: '430.00',
    net: '2000.93',
  },
  affiliations_en_attente: 1,
  retenues: [
    { code: 'CNSS', libelle: 'Cotisation CNSS', montant: '91.67' },
    { code: 'IPR', libelle: 'Impôt professionnel', montant: '217.04' },
  ],
  patronales: [{ code: 'CNSS-P', libelle: 'CNSS, part patronale', montant: null }],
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

async function mountTable() {
  const wrapper = mount(CalculTable, {
    global: { plugins: [PrimeVue], stubs: { teleport: true } },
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
  it('opens on the month in progress and never offers a closed one', async () => {
    const wrapper = await mountTable()
    expect(api.fetchCalcul).toHaveBeenCalledWith('2026-12')
    const options = wrapper.getComponent(Select).props('options') as { value: string }[]
    expect(options.map((o) => o.value)).toEqual(['2027-01', '2026-12'])
    expect(texteDe(wrapper, 'calcul-note')).toContain('non enregistré')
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
    expect(lisible(lignes(wrapper)[0]!)).toContain('281,54')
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
    expect(texteDe(wrapper, 'calcul-transport-retenu')).toBe('25,00 retenu')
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
    vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([PERIODES[2]!])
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

  it('has its tab only with its right', async () => {
    for (const permissions of [[], ['paie.view_calcul']]) {
      useAuthStore().user = { permissions } as never
      const wrapper = mount(PaieView, { global: { plugins: [PrimeVue] } })
      expect(wrapper.find('[data-test="tab-calcul"]').exists()).toBe(permissions.length > 0)
      wrapper.unmount()
    }
  })
})
