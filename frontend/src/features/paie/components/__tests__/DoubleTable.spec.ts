import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/double'
import type {
  AgentDouble,
  Bascule,
  Comparaison,
  DoublePaie,
  EcartDouble,
  Explication,
  ResumeDouble,
} from '@/features/paie/api/double'
import PaieView from '@/features/paie/views/PaieView.vue'
import * as periodesApi from '@/features/paie/api/periodes'
import * as referentiels from '@/features/referentiels/api/referentiels'
import * as http from '@/shared/utils/http'
import { ApiError } from '@/shared/utils/http'

import DoubleTable from '../DoubleTable.vue'

vi.mock('@/features/paie/api/double', async (original) => ({
  CAUSES: (await original<typeof api>()).CAUSES,
  annulerDouble: vi.fn<typeof api.annulerDouble>(),
  demarrerDouble: vi.fn<typeof api.demarrerDouble>(),
  expliquer: vi.fn<typeof api.expliquer>(),
  fetchComparaison: vi.fn<typeof api.fetchComparaison>(),
  fetchDouble: vi.fn<typeof api.fetchDouble>(),
  fetchDoubleFichier: vi.fn<typeof api.fetchDoubleFichier>(),
  fetchModele: vi.fn<typeof api.fetchModele>(),
  importerOfficiel: vi.fn<typeof api.importerOfficiel>(),
  retirerExplication: vi.fn<typeof api.retirerExplication>(),
  soumettreBascule: vi.fn<typeof api.soumettreBascule>(),
}))
vi.mock('@/features/paie/api/periodes')
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof http>()),
  telecharger: vi.fn<typeof http.telecharger>(),
}))

const OFFICIEL = {
  importe_le: '2026-12-22T09:00:00Z',
  importe_par: 'Ilunga Rose',
  agents: 3,
  net: '3065.39',
}
const RESUME: ResumeDouble = {
  mois: '2026-11',
  totaux: {
    syrh: { agents: 3, net: '3065.40' },
    officiel: { agents: 3, net: '3065.39' },
    ecart: '-0.01',
  },
  compares: 3,
  differents: 1,
  ecarts: 1,
  a_expliquer: 0,
  causes: [{ cause: 'arrondi', libelle: 'Arrondi', ecarts: 1, effet: '-0.01' }],
}
const DEBUT = {
  premier_mois: '2026-11',
  demarree_le: '2026-11-20T09:00:00Z',
  demarree_par: 'Ilunga Rose',
  verrou: '',
  annulable: true,
}
const EN_COURS: DoublePaie = {
  double: DEBUT,
  mois_possibles: [],
  mois: [
    { mois: '2026-11', etat: 'cloturee', officiel: OFFICIEL, comparaison: RESUME },
    { mois: '2026-12', etat: 'en_cours', officiel: null, comparaison: null },
  ],
  manques: ['La bascule demande deux mois clôturés. Mois clôturés : 1.'],
  bascule: null,
}
const BASCULE: Bascule = {
  operation: 9,
  mois: '2027-01',
  statut: 'soumise',
  statut_libelle: 'Soumise',
  soumise_par: 'Ilunga Rose',
  soumise_le: '2027-01-05T09:00:00Z',
  motif_rejet: '',
  resume: [RESUME, { ...RESUME, mois: '2026-12', causes: [], ecarts: 0 }],
}
const ECRITE: Explication = {
  id: 4,
  cause: 'arrondi',
  cause_libelle: 'Arrondi',
  motif: 'Arrondi au centime',
  auteur: 'Ilunga Rose',
  le: '2026-12-22T09:00:00Z',
  valable: true,
}

const ecart = (poste: string, extra: Partial<EcartDouble> = {}): EcartDouble => ({
  poste,
  libelle: poste.toUpperCase(),
  nature: 'retenue',
  syrh: '39.00',
  officiel: '39.01',
  ecart: '0.01',
  effet: '-0.01',
  explication: null,
  ...extra,
})
const agent = (id: number, ecarts: EcartDouble[], extra: Partial<AgentDouble> = {}) => ({
  agent: id,
  matricule: `M${id}`,
  agent_nom: `Agent ${id}`,
  unite: 12,
  unite_nom: 'Bureau carrière',
  unites: [12, 1],
  net_syrh: '1021.80',
  net_officiel: '1021.79',
  ecart: '-0.01',
  ecarts,
  ...extra,
})
const poste = (nom: string, libelle: string, agents: number, a_expliquer: number) => ({
  poste: nom,
  libelle,
  nature: '',
  agents,
  a_expliquer,
  ecart: '0.01',
  effet: '-0.01',
})
const COMPARAISON: Comparaison = {
  ...RESUME,
  ecarts: 4,
  a_expliquer: 3,
  etat: 'cloturee',
  officiel: OFFICIEL,
  enregistre: true,
  incomplets: [],
  postes: [
    poste(':presence:officiel', 'Absent de la paie officielle', 1, 1),
    poste('cnss', 'CNSS', 2, 1),
    poste('ipr', 'IPR', 1, 1),
  ],
  agents: [
    agent(1, [ecart('cnss'), ecart('ipr')]),
    agent(2, [ecart('cnss', { explication: ECRITE })]),
    agent(3, [ecart(':presence', { libelle: 'Absent de la paie officielle', officiel: null })], {
      unites: [30],
    }),
  ],
}

const lisible = (texte: string) => texte.replace(/[\u202f\u00a0]/g, ' ').replace(/\s+/g, ' ')
const LECTURE = ['paie.view_calcul', 'paie.view_doublepaie']
const ECRITURE = [...LECTURE, 'paie.gerer_double_paie']

async function monter(donnees: DoublePaie, permissions = ECRITURE) {
  useAuthStore().user = { permissions } as never
  vi.mocked(api.fetchDouble).mockResolvedValue(donnees)
  const wrapper = mount(DoubleTable, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof monter>>

const a = (wrapper: Wrapper, nom: string) => wrapper.find(`[data-test="${nom}"]`)
async function cliquer(wrapper: Wrapper, nom: string) {
  await wrapper.get(`[data-test="${nom}"]`).trigger('click')
  await flushPromises()
}
async function envoyer(wrapper: Wrapper, dialogue: string) {
  await wrapper.get(`[data-test="${dialogue}"] form`).trigger('submit')
  await flushPromises()
}
async function comparer(donnees = COMPARAISON, permissions = ECRITURE) {
  vi.mocked(api.fetchComparaison).mockResolvedValue(donnees)
  const wrapper = await monter(EN_COURS, permissions)
  await cliquer(wrapper, 'double-comparer')
  return wrapper
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([])
  vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  // The bar under the tabs of PaieView.
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  )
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

describe('Paie › Double paie', () => {
  it('has its tab with its rights only, and opens on it from « Validations »', async () => {
    vi.mocked(api.fetchDouble).mockResolvedValue({ double: null, mois_possibles: [] })
    for (const [permissions, attendu] of [
      [['paie.view_calcul'], false],
      [['paie.view_doublepaie'], false],
      [LECTURE, true],
    ] as const) {
      useAuthStore().user = { permissions } as never
      const router = createRouter({
        history: createMemoryHistory(),
        routes: [{ path: '/paie', component: PaieView }],
      })
      await router.push('/paie?onglet=double')
      const wrapper = mount(PaieView, { global: { plugins: [PrimeVue, ToastService, router] } })
      await flushPromises()
      expect(a(wrapper, 'tab-double').exists()).toBe(attendu)
      expect(a(wrapper, 'double-aucune').exists()).toBe(attendu)
      wrapper.unmount()
    }
  })

  it('starts the run on a month chosen among the possible ones', async () => {
    const wrapper = await monter({ double: null, mois_possibles: ['2026-11', '2026-12'] })
    vi.mocked(api.demarrerDouble).mockResolvedValue(EN_COURS)
    wrapper.getComponent(Select).vm.$emit('update:modelValue', '2026-12')
    await cliquer(wrapper, 'double-demarrer')
    await envoyer(wrapper, 'double-dialog')
    expect(api.demarrerDouble).toHaveBeenCalledWith('2026-12')
    expect(a(wrapper, 'double-entete').text()).toContain('Double paie depuis novembre 2026')
  })

  it('offers nothing to start to a reader, nor without a month', async () => {
    let wrapper = await monter({ double: null, mois_possibles: ['2026-11'] }, LECTURE)
    expect(a(wrapper, 'double-demarrer').exists()).toBe(false)
    wrapper.unmount()
    wrapper = await monter({ double: null, mois_possibles: [] })
    expect(a(wrapper, 'double-sans-mois').exists()).toBe(true)
  })

  it('lists the months and what the switch waits for', async () => {
    const wrapper = await monter(EN_COURS)
    const lignes = wrapper.findAll('[data-test="double-mois"] tbody tr').map((l) => l.text())
    expect(lisible(lignes[0]!)).toContain('3 agents, 3 065,39 USD')
    expect(lignes[0]).toContain('1 écart, tout est expliqué')
    expect(lignes[1]).toContain('À importer')
    expect(a(wrapper, 'double-manques').text()).toContain('Mois clôturés : 1')
    expect(a(wrapper, 'double-soumettre').exists()).toBe(false)
  })

  it('cancels it, and shows a refusal', async () => {
    const wrapper = await monter(EN_COURS)
    vi.mocked(api.annulerDouble).mockRejectedValueOnce(new ApiError(400, 'Mois clôturé.'))
    await cliquer(wrapper, 'double-annuler')
    await envoyer(wrapper, 'double-dialog')
    expect(a(wrapper, 'double-refus').text()).toContain('Mois clôturé.')
    vi.mocked(api.annulerDouble).mockResolvedValue({ double: null, mois_possibles: ['2026-11'] })
    await envoyer(wrapper, 'double-dialog')
    expect(a(wrapper, 'double-aucune').exists()).toBe(true)
  })

  it('submits the switch once nothing is missing', async () => {
    const wrapper = await monter({ ...EN_COURS, manques: [] })
    vi.mocked(api.soumettreBascule).mockResolvedValue({ operation: 9 })
    vi.mocked(api.fetchDouble).mockResolvedValue({
      ...EN_COURS,
      double: { ...DEBUT, verrou: 'La bascule est en cours de validation.' },
      manques: [],
      bascule: BASCULE,
    })
    await cliquer(wrapper, 'double-soumettre')
    expect(a(wrapper, 'double-dialog').text()).toContain('novembre 2026')
    await envoyer(wrapper, 'double-dialog')
    expect(api.soumettreBascule).toHaveBeenCalledOnce()
    expect(a(wrapper, 'double-resume').text()).toContain('Arrondi : 1')
    expect(a(wrapper, 'double-soumettre').exists()).toBe(false)
    expect(a(wrapper, 'double-importer').exists()).toBe(false) // locked (D18)
  })

  it('shows a rejection, then the approval', async () => {
    const rejet = { statut: 'rejetee', statut_libelle: 'Rejetée', motif_rejet: 'Trop tôt.' }
    let wrapper = await monter({ ...EN_COURS, bascule: { ...BASCULE, ...rejet } as Bascule })
    expect(a(wrapper, 'double-rejet').text()).toContain('Trop tôt.')
    expect(a(wrapper, 'double-importer').exists()).toBe(true)
    wrapper.unmount()
    wrapper = await monter({
      ...EN_COURS,
      double: { ...DEBUT, verrou: 'La bascule est approuvée.', annulable: false },
      bascule: { ...BASCULE, statut: 'validee' },
    })
    expect(a(wrapper, 'double-approuvee').text()).toContain('depuis janvier 2027')
    for (const nom of ['bascule', 'annuler', 'importer'])
      expect(a(wrapper, `double-${nom}`).exists()).toBe(false)
    expect(a(wrapper, 'double-comparer').exists()).toBe(true)
  })
})

describe('Import', () => {
  async function ouvrir() {
    const wrapper = await monter(EN_COURS)
    await cliquer(wrapper, 'double-importer')
    return wrapper
  }
  async function deposer(wrapper: Wrapper) {
    const champ = wrapper.get<HTMLInputElement>('[data-test="officiel-fichier"]')
    const fichier = new File(['x'], 'officiel.xlsx')
    Object.defineProperty(champ.element, 'files', { value: [fichier], configurable: true })
    await champ.trigger('change')
    await cliquer(wrapper, 'officiel-importer')
    return fichier
  }

  it('gives the template of the month', async () => {
    const modele = { nom: 'paie.xlsx', contenu: new Blob() }
    vi.mocked(api.fetchModele).mockResolvedValue(modele)
    const wrapper = await ouvrir()
    expect(a(wrapper, 'officiel-remplace').exists()).toBe(true)
    await cliquer(wrapper, 'officiel-modele')
    expect(api.fetchModele).toHaveBeenCalledWith('2026-11')
    expect(http.telecharger).toHaveBeenCalledWith(modele)
  })

  it('lists the errors of the cells, then shows the comparison', async () => {
    const erreurs = [{ ligne: 3, colonne: 'Net à payer', message: 'Net à payer obligatoire.' }]
    vi.mocked(api.importerOfficiel).mockRejectedValueOnce(
      new ApiError(400, '', {}, { nombre: 12, erreurs }),
    )
    const wrapper = await ouvrir()
    await deposer(wrapper)
    expect(a(wrapper, 'officiel-erreurs-titre').text()).toContain('12 erreurs')
    expect(a(wrapper, 'officiel-erreurs').text()).toContain('Net à payer obligatoire.')
    vi.mocked(api.importerOfficiel).mockResolvedValue(COMPARAISON)
    const fichier = await deposer(wrapper)
    expect(api.importerOfficiel).toHaveBeenLastCalledWith('2026-11', fichier)
    expect(a(wrapper, 'officiel-dialog').exists()).toBe(false)
    expect(a(wrapper, 'comparaison').exists()).toBe(true)
  })

  it('says why a whole file is refused', async () => {
    const refus = "Le fichier n'est pas un classeur Excel."
    vi.mocked(api.importerOfficiel).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { fichier: [refus] }, { fichier: [refus] }),
    )
    const wrapper = await ouvrir()
    await deposer(wrapper)
    expect(a(wrapper, 'officiel-refus').text()).toContain(refus)
  })
})

describe('Comparaison', () => {
  const lignes = (wrapper: Wrapper) =>
    wrapper.findAll('[data-test="comparaison-ecarts"] tbody tr').map((l) => lisible(l.text()))

  it('shows a row per difference, with its explanation', async () => {
    const wrapper = await comparer()
    expect(api.fetchComparaison).toHaveBeenCalledWith('2026-11')
    expect(a(wrapper, 'comparaison-etat').text()).toContain('3 écarts à expliquer')
    expect(lignes(wrapper)).toHaveLength(4)
    expect(lignes(wrapper)[2]).toContain('« Arrondi au centime » Ilunga Rose')
    expect(lignes(wrapper)[3]).toContain('absent')
  })

  it('filters by item and by state, and gives the files of the filters', async () => {
    const wrapper = await comparer()
    await wrapper.findAll('[data-test="comparaison-poste"]')[0]!.trigger('click')
    expect(lignes(wrapper)).toHaveLength(1)
    expect(lignes(wrapper)[0]).toContain('Agent 3')
    await wrapper.findAll('[data-test="comparaison-poste"]')[1]!.trigger('click')
    expect(lignes(wrapper)).toHaveLength(2)
    wrapper
      .getComponent('[data-test="comparaison-filtre-etat"]')
      // @ts-expect-error the component behind the attribute is a Select
      .vm.$emit('update:modelValue', 'expliques')
    await flushPromises()
    expect(lignes(wrapper)).toHaveLength(1)
    vi.mocked(api.fetchDoubleFichier).mockResolvedValue({ nom: 'x.pdf', contenu: new Blob() })
    await cliquer(wrapper, 'comparaison-pdf')
    expect(api.fetchDoubleFichier).toHaveBeenCalledWith('pdf', '2026-11', {
      unite: null,
      poste: 'cnss',
      etat: 'expliques',
    })
  })

  async function remplir(wrapper: Wrapper, motif: string) {
    wrapper
      .getComponent('[data-test="explication-cause"]')
      // @ts-expect-error the component behind the attribute is a Select
      .vm.$emit('update:modelValue', 'regle')
    await wrapper.get('[data-test="explication-motif"]').setValue(motif)
    await envoyer(wrapper, 'explication-dialog')
  }

  it('explains one difference, and shows a refusal', async () => {
    const wrapper = await comparer()
    await wrapper.findAll('[data-test="comparaison-expliquer"]')[0]!.trigger('click')
    await flushPromises()
    await envoyer(wrapper, 'explication-dialog')
    expect(a(wrapper, 'explication-dialog').text()).toContain('Choisissez une cause.')
    vi.mocked(api.expliquer).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', { motif: ['Trop court.'] }, { motif: ['Trop court.'] }),
    )
    await remplir(wrapper, 'Non')
    expect(a(wrapper, 'explication-erreur').text()).toBe('Trop court.')
    vi.mocked(api.expliquer).mockResolvedValue({ nombre: 1 })
    await remplir(wrapper, 'Une autre règle')
    expect(api.expliquer).toHaveBeenLastCalledWith('2026-11', {
      poste: 'cnss',
      agents: [1],
      cause: 'regle',
      motif: 'Une autre règle',
    })
    expect(a(wrapper, 'explication-dialog').exists()).toBe(false)
    expect(api.fetchComparaison).toHaveBeenCalledTimes(2)
  })

  it('explains together those of the filters, one call per item', async () => {
    const wrapper = await comparer()
    expect(
      wrapper.get('[data-test="comparaison-expliquer-ensemble"]').attributes('disabled'),
    ).toBeDefined()
    await wrapper.get('[data-test="comparaison-ecarts"] thead input').setValue(true)
    await flushPromises()
    await cliquer(wrapper, 'comparaison-expliquer-ensemble')
    expect(a(wrapper, 'explication-postes').text()).toContain('CNSS : 2 agents')
    expect(a(wrapper, 'explication-remplace').text()).toContain('1 écart a déjà')
    vi.mocked(api.expliquer).mockResolvedValue({ nombre: 1 })
    await remplir(wrapper, 'Une autre règle')
    expect(vi.mocked(api.expliquer).mock.calls.map(([, d]) => [d.poste, d.agents])).toEqual([
      ['cnss', [1, 2]],
      ['ipr', [1]],
      [':presence', [3]],
    ])
  })

  it('withdraws an explanation', async () => {
    const wrapper = await comparer()
    await wrapper.findAll('[data-test="comparaison-expliquer"]')[2]!.trigger('click')
    await flushPromises()
    vi.mocked(api.retirerExplication).mockResolvedValue()
    await cliquer(wrapper, 'explication-retirer')
    expect(api.retirerExplication).toHaveBeenCalledWith(4)
  })

  it('asks again for an explanation whose amounts changed', async () => {
    const perimee = ecart('cnss', { explication: { ...ECRITE, valable: false } })
    const wrapper = await comparer({ ...COMPARAISON, agents: [agent(1, [perimee])] })
    expect(lignes(wrapper)[0]).toContain('à expliquer à nouveau')
  })

  it('is read-only for the Direction RH', async () => {
    const wrapper = await comparer(COMPARAISON, LECTURE)
    expect(a(wrapper, 'comparaison-ecarts').exists()).toBe(true)
    for (const nom of [
      'comparaison-expliquer',
      'comparaison-expliquer-ensemble',
      'double-importer',
    ])
      expect(a(wrapper, nom).exists()).toBe(false)
  })

  it('says when it cannot be computed', async () => {
    vi.mocked(api.fetchComparaison).mockRejectedValue(new ApiError(400, 'Paramètre manquant.'))
    const wrapper = await monter(EN_COURS)
    await cliquer(wrapper, 'double-comparer')
    expect(a(wrapper, 'double-refus-comparaison').text()).toContain('Paramètre manquant.')
  })
})
