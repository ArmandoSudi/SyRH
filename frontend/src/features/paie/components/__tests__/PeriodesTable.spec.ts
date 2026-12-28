import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as calculApi from '@/features/paie/api/calcul'
import type { Calcul } from '@/features/paie/api/calcul'
import * as controleApi from '@/features/paie/api/controle'
import type { Controle } from '@/features/paie/api/controle'
import * as api from '@/features/paie/api/periodes'
import type { PeriodePaieDetail } from '@/features/paie/api/periodes'
import type { Decision } from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import PeriodesTable from '../PeriodesTable.vue'

vi.mock('@/features/paie/api/periodes')
vi.mock('@/features/paie/api/controle')
vi.mock('@/features/paie/api/envois')
vi.mock('@/features/paie/api/calcul', async (original) => ({
  ...(await original<typeof calculApi>()),
  fetchCalcul: vi.fn<typeof calculApi.fetchCalcul>(),
}))

const EN_CIRCUIT = 'La clôture de ce mois est en cours de validation.'
const PRECEDENT = "Le mois de décembre 2026 doit d'abord être clôturé."

function decision(id: number, resultat: string, auteur: string, motif = ''): Decision {
  return {
    id,
    etape: 'validation',
    etape_libelle: 'Validation',
    resultat: resultat.toLowerCase(),
    resultat_libelle: resultat,
    motif,
    approbation_incluse: false,
    auteur,
    date_creation: '2026-12-10T09:00:00Z',
  }
}

const NOVEMBRE: PeriodePaieDetail = {
  id: 1,
  mois: '2026-11',
  etat: 'cloturee',
  etat_libelle: 'Clôturée',
  demarree_le: '2026-11-20T09:00:00Z',
  demarree_par: 'Ilunga Rose',
  cloture: {
    statut: 'validee',
    statut_libelle: 'Validée',
    auteur: 'Ilunga Rose',
    date_soumission: '2026-11-28T09:00:00Z',
  },
  cloturee_le: '2026-11-30T09:00:00Z',
  blocage_demarrage: 'Le traitement de ce mois a déjà démarré.',
  blocage_cloture: 'Ce mois de paie est clôturé : il ne peut plus être modifié.',
  releve_manquant: false,
  prime_scolarite: false,
  en_double: false,
  officiel_manquant: false,
  chiffres: { agents: 24, total_brut: '30000.00', total_retenues: '5000.50', net: '26000.00' },
  decisions: [decision(1, 'Soumise', 'Ilunga Rose'), decision(2, 'Approuvée', 'Mukendi Patrick')],
}
const DECEMBRE: PeriodePaieDetail = {
  ...NOVEMBRE,
  id: 2,
  mois: '2026-12',
  etat: 'en_cours',
  etat_libelle: 'En cours',
  cloture: null,
  cloturee_le: null,
  blocage_cloture: '',
  chiffres: null,
  decisions: [],
}
const SOUMIS: PeriodePaieDetail = {
  ...DECEMBRE,
  cloture: { ...NOVEMBRE.cloture!, statut: 'a_approuver', statut_libelle: 'À approuver' },
  blocage_cloture: EN_CIRCUIT,
  chiffres: NOVEMBRE.chiffres,
}
const REJETE: PeriodePaieDetail = {
  ...DECEMBRE,
  cloture: { ...NOVEMBRE.cloture!, statut: 'rejetee', statut_libelle: 'Rejetée' },
  decisions: [
    decision(3, 'Soumise', 'Ilunga Rose'),
    decision(4, 'Rejetée', 'Kasa Jean', 'Le total ne correspond pas.'),
  ],
}
const JANVIER: PeriodePaieDetail = {
  ...DECEMBRE,
  id: 3,
  mois: '2027-01',
  etat: 'ouverte',
  etat_libelle: 'Ouverte',
  demarree_le: null,
  demarree_par: null,
  blocage_demarrage: '',
  blocage_cloture: "Le traitement de ce mois n'a pas démarré.",
}

/** What « Calcul » answers for the month to submit; only its totals are read. */
const SIMULATION = {
  mois: '2026-12',
  agents: [{}, {}, {}],
  problemes: 0,
  total: { total_brut: '3510.00', total_retenues: '444.60', net: '3065.40' },
} as Calcul

/** Only the anomalies left are read. */
const controle = (a_justifier: number) => ({ rapport: { a_justifier } }) as Controle

/** French numbers use no-break spaces. */
const lisible = (texte: string) => texte.replace(/[\u202f\u00a0]/g, ' ')

const EDITEUR = ['paie.add_periodepaie', 'paie.change_periodepaie', 'paie.soumettre_cloture']

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function mountTable(periodes: PeriodePaieDetail[], url = '/paie') {
  vi.mocked(api.fetchPeriodes).mockResolvedValue(periodes)
  vi.mocked(api.fetchPeriode).mockImplementation(async (id) => periodes.find((p) => p.id === id)!)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/paie', component: { template: '<div />' } },
      { path: '/releve', name: 'agents-absences-paie', component: { template: '<div />' } },
    ],
  })
  await router.push(url)
  const wrapper = mount(PeriodesTable, {
    global: { plugins: [PrimeVue, ToastService, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

type Wrapper = Awaited<ReturnType<typeof mountTable>>

const boutons = (wrapper: Wrapper) =>
  ['ouvrir', 'demarrer', 'choisir-scolarite', 'soumettre'].filter((nom) =>
    wrapper.find(`[data-test="periode-${nom}"]`).exists(),
  )

async function confirmer(wrapper: Wrapper, nom: string) {
  await wrapper.get(`[data-test="periode-${nom}"]`).trigger('click')
  await flushPromises()
  await wrapper.get('[data-test="periode-dialog"] form').trigger('submit')
  await flushPromises()
}

describe('Paie › Périodes', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(calculApi.fetchCalcul).mockResolvedValue(SIMULATION)
    vi.mocked(controleApi.fetchControle).mockResolvedValue(controle(0))
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('offers the payslips of a month with figures only', async () => {
    signIn('paie.view_calcul')
    expect((await mountTable([SOUMIS])).find('[data-test="bulletins"]').exists()).toBe(true)
    expect((await mountTable([REJETE])).find('[data-test="bulletins"]').exists()).toBe(false)
    signIn()
    expect((await mountTable([SOUMIS])).find('[data-test="bulletins"]').exists()).toBe(false)
  })

  it('lists the months with their state and where the closing waits', async () => {
    signIn()
    const wrapper = await mountTable([SOUMIS, NOVEMBRE])
    const rows = wrapper.findAll('[data-test="periodes"] tbody tr').map((tr) => tr.text())
    expect(rows[0]).toContain('décembre 2026')
    expect(rows[0]).toContain('En cours')
    expect(rows[0]).toContain('À approuver')
    expect(rows[1]).toContain('Clôturée')
    expect(rows[1]).toContain('le 30/11/2026')
    expect(wrapper.get('[data-test="periode-note"]').text()).toBe(EN_CIRCUIT)
  })

  it('says that the official payroll pays a month, and that its figures are to import', async () => {
    signIn(...EDITEUR)
    const double = { ...DECEMBRE, en_double: true, officiel_manquant: true }
    const wrapper = await mountTable([double, NOVEMBRE])
    expect(wrapper.findAll('[data-test="periode-double"]')).toHaveLength(1)
    expect(wrapper.get('[data-test="periode-note-double"]').text()).toContain('sans virement')
    await wrapper.get('[data-test="periode-soumettre"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="periode-sans-officiel"]').text()).toContain('pas encore')
    // It does not stop the closing (parallel run D3).
    expect(wrapper.get('[data-test="periode-confirmer"]').attributes('disabled')).toBeUndefined()
  })

  it('shows the rejection reason, and opens the month of the address', async () => {
    signIn()
    const wrapper = await mountTable([JANVIER, REJETE], '/paie?mois=2026-12')
    expect(wrapper.get('[data-test="periode-mois"]').text()).toBe('décembre 2026')
    const decisions = wrapper.findAll('[data-test="periode-decision"]').map((li) => li.text())
    expect(decisions[1]).toContain('Clôture rejetée par Kasa Jean')
    expect(decisions[1]).toContain('Le total ne correspond pas.')
  })

  it('offers each action in the state that allows it only', async () => {
    signIn(...EDITEUR)
    const cas: [PeriodePaieDetail[], string[]][] = [
      [[], ['ouvrir']],
      [[DECEMBRE], ['ouvrir', 'choisir-scolarite', 'soumettre']],
      [[REJETE], ['ouvrir', 'choisir-scolarite', 'soumettre']],
      [[SOUMIS], ['ouvrir']],
      [[NOVEMBRE], ['ouvrir']],
      [[JANVIER], ['demarrer']],
      [[{ ...JANVIER, blocage_demarrage: PRECEDENT }], []],
    ]
    for (const [periodes, attendus] of cas) {
      const wrapper = await mountTable(periodes)
      expect(boutons(wrapper)).toEqual(attendus)
      wrapper.unmount()
    }
  })

  it('offers no action without the rights', async () => {
    signIn()
    for (const periodes of [[], [DECEMBRE], [JANVIER]]) {
      const wrapper = await mountTable(periodes)
      expect(boutons(wrapper)).toEqual([])
      wrapper.unmount()
    }
  })

  it('links to the statement the closing waits for, and leaves the school bonus free', async () => {
    const attend: PeriodePaieDetail = {
      ...DECEMBRE,
      blocage_cloture: "Le relevé pour la paie de ce mois n'est pas validé.",
      releve_manquant: true,
    }
    signIn(...EDITEUR, 'agents.view_absences_paie')
    let wrapper = await mountTable([attend])
    expect(boutons(wrapper)).not.toContain('soumettre')
    expect(boutons(wrapper)).toContain('choisir-scolarite')
    expect(wrapper.get('[data-test="periode-note"]').text()).toContain("n'est pas validé")
    expect(wrapper.get('[data-test="periode-lien-releve"]').attributes('href')).toBe(
      '/releve?mois=2026-12',
    )
    wrapper.unmount()

    signIn(...EDITEUR)
    wrapper = await mountTable([attend])
    expect(wrapper.find('[data-test="periode-lien-releve"]').exists()).toBe(false)
    wrapper.unmount()

    signIn(...EDITEUR, 'agents.view_absences_paie')
    wrapper = await mountTable([SOUMIS])
    expect(wrapper.find('[data-test="periode-lien-releve"]').exists()).toBe(false)
  })

  it('opens the month after the last', async () => {
    signIn(...EDITEUR)
    vi.mocked(api.ouvrirPeriode).mockResolvedValue(JANVIER)
    const wrapper = await mountTable([DECEMBRE])
    await wrapper.get('[data-test="periode-ouvrir"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="periode-dialog"]').text()).toContain('janvier 2027')
    expect(wrapper.find('[data-test="periode-premier"]').exists()).toBe(false)
    await wrapper.get('[data-test="periode-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.ouvrirPeriode).toHaveBeenCalledWith('2027-01')
    expect(wrapper.get('[data-test="periode-mois"]').text()).toBe('janvier 2027')
  })

  it('lets the first month be chosen', async () => {
    signIn(...EDITEUR)
    vi.mocked(api.ouvrirPeriode).mockResolvedValue(JANVIER)
    const wrapper = await mountTable([])
    await wrapper.get('[data-test="periode-ouvrir"]').trigger('click')
    await flushPromises()
    wrapper
      .get('[data-test="periode-premier"]')
      .findComponent({ name: 'DatePicker' })
      .vm.$emit('update:modelValue', new Date(2027, 0, 1))
    await flushPromises()
    await wrapper.get('[data-test="periode-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.ouvrirPeriode).toHaveBeenCalledWith('2027-01')
  })

  it('starts a month, and submits the closing after a confirmation naming it', async () => {
    signIn(...EDITEUR)
    vi.mocked(api.demarrerPeriode).mockResolvedValue({ ...DECEMBRE, id: 3, mois: '2027-01' })
    let wrapper = await mountTable([JANVIER])
    await confirmer(wrapper, 'demarrer')
    expect(api.demarrerPeriode).toHaveBeenCalledWith(3)
    wrapper.unmount()

    vi.mocked(api.soumettreCloture).mockResolvedValue(SOUMIS)
    wrapper = await mountTable([DECEMBRE])
    await wrapper.get('[data-test="periode-soumettre"]').trigger('click')
    await flushPromises()
    expect(api.soumettreCloture).not.toHaveBeenCalled()
    expect(wrapper.get('[data-test="periode-dialog"]').text()).toContain('décembre 2026')
    await wrapper.get('[data-test="periode-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.soumettreCloture).toHaveBeenCalledWith(2)
    expect(boutons(wrapper)).not.toContain('soumettre')
  })

  it('shows the four figures before submitting, and none to confirm while agents are incomplete', async () => {
    signIn(...EDITEUR)
    let wrapper = await mountTable([DECEMBRE])
    await wrapper.get('[data-test="periode-soumettre"]').trigger('click')
    await flushPromises()
    expect(calculApi.fetchCalcul).toHaveBeenCalledWith('2026-12')
    const chiffres = lisible(
      wrapper.get('[data-test="periode-dialog"] [data-test="chiffres-mois"]').text(),
    )
    for (const attendu of ['3', '3 510,00 USD', '444,60 USD', '3 065,40 USD'])
      expect(chiffres).toContain(attendu)
    wrapper.unmount()

    vi.mocked(calculApi.fetchCalcul).mockResolvedValue({ ...SIMULATION, problemes: 2 })
    wrapper = await mountTable([DECEMBRE])
    await confirmer(wrapper, 'soumettre')
    expect(wrapper.get('[data-test="periode-a-completer"]').text()).toContain(
      '2 agents à compléter',
    )
    expect(wrapper.get('[data-test="periode-confirmer"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-test="chiffres-mois"]').exists()).toBe(false)
    expect(api.soumettreCloture).not.toHaveBeenCalled()
    await wrapper.get('[data-test="periode-vers-calcul"]').trigger('click')
    expect(wrapper.emitted('calcul')).toEqual([['2026-12']])
  })

  it('waits for the anomalies of the control report, and leads to them', async () => {
    signIn(...EDITEUR)
    vi.mocked(controleApi.fetchControle).mockResolvedValue(controle(2))
    let wrapper = await mountTable([DECEMBRE])
    await confirmer(wrapper, 'soumettre')
    expect(controleApi.fetchControle).toHaveBeenCalledWith('2026-12')
    expect(wrapper.get('[data-test="periode-a-justifier"]').text()).toContain(
      '2 écarts sans cause enregistrée',
    )
    expect(wrapper.get('[data-test="periode-confirmer"]').attributes('disabled')).toBeDefined()
    expect(api.soumettreCloture).not.toHaveBeenCalled()
    await wrapper.get('[data-test="periode-vers-controle"]').trigger('click')
    expect(wrapper.emitted('controle')).toEqual([['2026-12']])
    wrapper.unmount()

    // A month without a reference has no report, and closes.
    vi.mocked(controleApi.fetchControle).mockResolvedValue({ rapport: null } as Controle)
    vi.mocked(api.soumettreCloture).mockResolvedValue(SOUMIS)
    wrapper = await mountTable([DECEMBRE])
    await confirmer(wrapper, 'soumettre')
    expect(api.soumettreCloture).toHaveBeenCalledWith(2)
  })

  it('shows the figures saved with a month, and leads to them', async () => {
    signIn('paie.view_calcul')
    let wrapper = await mountTable([NOVEMBRE])
    expect(lisible(wrapper.get('[data-test="periode-chiffres"]').text())).toContain('26 000,00 USD')
    await wrapper.get('[data-test="periode-lien-calcul"]').trigger('click')
    expect(wrapper.emitted('calcul')).toEqual([['2026-11']])
    await wrapper.get('[data-test="periode-lien-controle"]').trigger('click')
    expect(wrapper.emitted('controle')).toEqual([['2026-11']])
    wrapper.unmount()

    wrapper = await mountTable([REJETE])
    expect(wrapper.find('[data-test="periode-chiffres"]').exists()).toBe(false)
  })

  it("shows the server's refusal in the dialog, which stays open", async () => {
    signIn(...EDITEUR)
    vi.mocked(api.soumettreCloture).mockRejectedValue(
      new ApiError(400, 'API responded 400', { non_field_errors: [EN_CIRCUIT] }),
    )
    const wrapper = await mountTable([DECEMBRE])
    await confirmer(wrapper, 'soumettre')
    expect(wrapper.get('[data-test="periode-refus"]').text()).toContain(EN_CIRCUIT)
  })

  it('sets the month of the school bonus, shows its mark and takes it off', async () => {
    signIn(...EDITEUR)
    const VERSE = { ...DECEMBRE, prime_scolarite: true }
    vi.mocked(api.verserScolarite).mockResolvedValue(VERSE)
    vi.mocked(api.retirerScolarite).mockResolvedValue(DECEMBRE)
    const wrapper = await mountTable([DECEMBRE, NOVEMBRE])
    expect(wrapper.find('[data-test="periode-scolarite"]').exists()).toBe(false)
    const bouton = () => wrapper.get('[data-test="periode-choisir-scolarite"]')
    expect(bouton().text()).toBe('Verser la prime de scolarité')
    vi.mocked(api.fetchPeriodes).mockResolvedValue([VERSE, NOVEMBRE])
    await bouton().trigger('click')
    await flushPromises()
    expect(api.verserScolarite).not.toHaveBeenCalled()
    expect(wrapper.get('[data-test="periode-dialog"]').text()).toContain('décembre 2026')
    await wrapper.get('[data-test="periode-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.verserScolarite).toHaveBeenCalledWith(2)
    expect(wrapper.findAll('[data-test="periode-scolarite"]')).toHaveLength(1)
    expect(wrapper.get('[data-test="periode-note-scolarite"]').text()).toContain('2026')
    expect(bouton().text()).toBe('Retirer la prime de scolarité')
    await confirmer(wrapper, 'choisir-scolarite')
    expect(api.retirerScolarite).toHaveBeenCalledWith(2)
  })

  it('shows the mark without the button to who only reads, and a refusal in the dialog', async () => {
    signIn()
    let wrapper = await mountTable([{ ...DECEMBRE, prime_scolarite: true }])
    expect(wrapper.find('[data-test="periode-scolarite"]').exists()).toBe(true)
    expect(boutons(wrapper)).toEqual([])
    wrapper.unmount()

    const AUTRE = 'La prime de scolarité de 2026 est déjà versée avec la paie de novembre 2026.'
    signIn(...EDITEUR)
    vi.mocked(api.verserScolarite).mockRejectedValue(
      new ApiError(400, 'API responded 400', { non_field_errors: [AUTRE] }),
    )
    wrapper = await mountTable([DECEMBRE])
    await confirmer(wrapper, 'choisir-scolarite')
    expect(wrapper.get('[data-test="periode-refus"]').text()).toContain(AUTRE)
  })
})
