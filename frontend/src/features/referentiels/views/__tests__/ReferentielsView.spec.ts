import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as editionApi from '@/features/referentiels/api/edition'
import * as api from '@/features/referentiels/api/referentiels'
import type {
  JourFerie,
  Banque,
  Categorie,
  Echelon,
  Fonction,
  Grade,
  MotifSortie,
  Parametre,
  PieceRequise,
  TypeAbsence,
  TypeContrat,
  TypeDistinction,
  TypeDocument,
  TypeSanction,
  TypeSuspension,
  Site,
  Unite,
} from '@/features/referentiels/api/referentiels'
import { useReferentielsStore } from '@/features/referentiels/stores/referentiels'
import { localDate } from '@/shared/utils/dates'

import ReferentielsView from '../ReferentielsView.vue'

vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/features/referentiels/api/edition')

const SITE = { id: 1, code: 'KIN', nom: 'Siège — Kinshasa' }

function unite(id: number, code: string, type: Unite['type'], parent: number | null, nom: string) {
  return {
    id,
    code,
    nom,
    type,
    type_libelle: {
      direction: 'Direction',
      departement: 'Département',
      service: 'Service',
      bureau: 'Bureau',
    }[type],
    parent,
    site: SITE,
    date_ouverture: '2015-01-01',
    date_fermeture: null,
  } satisfies Unite
}

const SITES: Site[] = [
  { ...SITE, ville: 'Kinshasa', siege: true, date_fermeture: null },
  {
    id: 2,
    code: 'LUB',
    nom: 'Lubumbashi',
    ville: 'Lubumbashi',
    siege: false,
    date_fermeture: null,
  },
]

const PERIODE = { date_ouverture: '2015-01-01', date_fermeture: null }
const CATEGORIES: Categorie[] = [
  { id: 1, code: 'AM', nom: 'Agents de maîtrise', rang: 2, ...PERIODE },
  { id: 2, code: 'CD', nom: 'Cadres de direction', rang: 4, ...PERIODE },
]
const GRADES: Grade[] = [
  { id: 1, code: 'DIR', nom: 'Directeur', categorie: 2, rang: 2, ...PERIODE },
  { id: 2, code: 'AGM', nom: 'Agent de maîtrise', categorie: 1, rang: 1, ...PERIODE },
]
const ECHELONS: Echelon[] = [
  { id: 1, grade: 1, numero: 1, libelle: 'DIR — Échelon 1', ...PERIODE },
  { id: 2, grade: 1, numero: 2, libelle: 'DIR — Échelon 2', ...PERIODE },
]

const FONCTIONS: Fonction[] = [
  {
    id: 1,
    code: 'CS',
    nom: 'Chef de service',
    nature: 'responsabilite',
    nature_libelle: 'Responsabilité',
    niveau_hierarchique: 3,
    niveau_hierarchique_libelle: 'Chef de service',
    ...PERIODE,
  },
  {
    id: 2,
    code: 'CE',
    nom: 'Analyste régulation',
    nature: 'execution',
    nature_libelle: 'Exécution',
    niveau_hierarchique: null,
    niveau_hierarchique_libelle: null,
    date_ouverture: '2024-01-01',
    date_fermeture: null,
  },
  {
    id: 3,
    code: 'JUR',
    nom: 'Juriste',
    nature: 'execution',
    nature_libelle: 'Exécution',
    niveau_hierarchique: null,
    niveau_hierarchique_libelle: null,
    ...PERIODE,
  },
]

const TYPES: TypeContrat[] = [
  {
    id: 1,
    code: 'CDD',
    nom: 'Contrat à durée déterminée',
    duree_determinee: true,
    periode_essai: true,
    ...PERIODE,
  },
  {
    id: 2,
    code: 'CDI',
    nom: 'Contrat à durée indéterminée',
    duree_determinee: false,
    periode_essai: true,
    ...PERIODE,
  },
  { id: 3, code: 'STG', nom: 'Stage', duree_determinee: true, periode_essai: false, ...PERIODE },
]

const TYPES_DOCUMENT: TypeDocument[] = [
  {
    id: 1,
    code: 'CTR',
    nom: 'Contrat signé',
    confidentiel: false,
    groupes_autorises: [],
    groupes_autorises_noms: [],
    ...PERIODE,
  },
  {
    id: 2,
    code: 'DEC',
    nom: 'Décision',
    confidentiel: false,
    groupes_autorises: [],
    groupes_autorises_noms: [],
    ...PERIODE,
  },
]
const PIECES: PieceRequise[] = [
  {
    id: 1,
    evenement: 'engagement',
    evenement_libelle: 'Engagement',
    type_document: 1,
    obligatoire: true,
    ...PERIODE,
  },
  {
    id: 2,
    evenement: 'promotion',
    evenement_libelle: 'Promotion',
    type_document: 2,
    obligatoire: true,
    ...PERIODE,
  },
  {
    id: 3,
    evenement: 'formation',
    evenement_libelle: 'Formation',
    type_document: 2,
    obligatoire: false,
    ...PERIODE,
  },
]

const MOTIFS: MotifSortie[] = [
  {
    id: 1,
    code: 'DCD',
    nom: 'Décès',
    type_document: 7,
    type_document_libelle: 'ADC — Acte de décès',
    retraite: false,
    deces: true,
    agents: true,
    stagiaires: false,
    consultants: false,
    ...PERIODE,
  },
  {
    id: 2,
    code: 'DEM',
    nom: 'Démission',
    type_document: 8,
    type_document_libelle: 'LDM — Lettre de démission',
    retraite: false,
    deces: false,
    agents: true,
    stagiaires: true,
    consultants: false,
    ...PERIODE,
  },
  {
    id: 3,
    code: 'RET-ANC',
    nom: 'Retraite pour ancienneté',
    type_document: 9,
    type_document_libelle: 'DRT — Décision de retraite',
    retraite: true,
    deces: false,
    agents: true,
    stagiaires: false,
    consultants: false,
    ...PERIODE,
  },
]
const SUSPENSIONS: TypeSuspension[] = [
  {
    id: 1,
    code: 'DETA',
    nom: 'Détachement',
    evenement: 'detachement',
    evenement_libelle: 'Détachement',
    type_document: 2,
    type_document_libelle: 'DEC — Décision',
    compte_anciennete: true,
    duree_max_mois: null,
    renouvellements_max: null,
    ...PERIODE,
  },
  {
    id: 2,
    code: 'DISPO',
    nom: 'Mise en disponibilité',
    evenement: 'disponibilite',
    evenement_libelle: 'Mise en disponibilité',
    type_document: 2,
    type_document_libelle: 'DEC — Décision',
    compte_anciennete: false,
    duree_max_mois: 24,
    renouvellements_max: 1,
    ...PERIODE,
  },
]

const SANCTIONS: TypeSanction[] = [
  {
    id: 1,
    code: 'BLA',
    nom: 'Blâme',
    type_document: 2,
    type_document_libelle: 'DEC — Décision',
    retenue: false,
    datee: false,
    ...PERIODE,
  },
  {
    id: 2,
    code: 'MAP',
    nom: 'Mise à pied',
    type_document: 2,
    type_document_libelle: 'DEC — Décision',
    retenue: true,
    datee: true,
    ...PERIODE,
  },
]

const DISTINCTIONS: TypeDistinction[] = [
  {
    id: 1,
    code: 'PRX',
    nom: 'Prime exceptionnelle',
    type_document: 2,
    type_document_libelle: 'DEC — Décision',
    montant: true,
    ...PERIODE,
  },
]

const ABSENCES: TypeAbsence[] = [
  {
    id: 1,
    code: 'CA',
    nom: 'Congé annuel',
    effet_paie: 'remuneree',
    effet_paie_libelle: 'Rémunérée',
    nature: 'ordinaire',
    nature_libelle: 'Ordinaire',
    type_document: null,
    type_document_libelle: null,
    duree_max: null,
    unite_duree: '',
    compte_conge: true,
    avec_validation: true,
    compte_absenteisme: false,
    ...PERIODE,
  },
  {
    id: 2,
    code: 'MAL',
    nom: 'Congé de maladie',
    effet_paie: 'transport_retenu',
    effet_paie_libelle: 'Transport non versé',
    nature: 'maladie',
    nature_libelle: 'Maladie',
    type_document: 3,
    type_document_libelle: 'CMD — Certificat médical',
    duree_max: 6,
    unite_duree: 'mois',
    compte_conge: false,
    avec_validation: true,
    compte_absenteisme: true,
    ...PERIODE,
  },
  {
    id: 3,
    code: 'INJ',
    nom: 'Absence injustifiée',
    effet_paie: 'non_remuneree',
    effet_paie_libelle: 'Non rémunérée',
    nature: 'ordinaire',
    nature_libelle: 'Ordinaire',
    type_document: null,
    type_document_libelle: null,
    duree_max: 3,
    unite_duree: 'jours',
    compte_conge: false,
    avec_validation: false,
    compte_absenteisme: true,
    ...PERIODE,
  },
]

const FERIES: JourFerie[] = [
  { id: 1, nom: 'Nouvel an', jour: 1, mois: 1, mois_libelle: 'janvier', annee: null, ...PERIODE },
  {
    id: 2,
    nom: 'Deuil national',
    jour: 13,
    mois: 4,
    mois_libelle: 'avril',
    annee: 2026,
    ...PERIODE,
  },
  { id: 3, nom: 'Indépendance', jour: 30, mois: 6, mois_libelle: 'juin', annee: null, ...PERIODE },
]

const BANQUES: Banque[] = [
  { id: 1, code: 'BCF', nom: 'Banque Commerciale du Fleuve', swift: 'BCFLCDKI', ...PERIODE },
  { id: 2, code: 'TRC', nom: 'Trésor Crédit', swift: '', ...PERIODE },
  {
    id: 3,
    code: 'UBK',
    nom: 'Union Bank Kivu-Kasaï',
    swift: 'UBKKCDKI',
    date_ouverture: '2022-01-01',
    date_fermeture: null,
  },
]

const PARAMETRES: Parametre[] = [
  {
    id: 1,
    cle: 'age_limite_enfant',
    cle_libelle: 'Âge limite des enfants à charge',
    unite: 'ans',
    valeur: 25,
    ...PERIODE,
  },
  {
    id: 2,
    cle: 'age_retraite',
    cle_libelle: 'Âge de la retraite',
    unite: 'ans',
    valeur: 65,
    ...PERIODE,
  },
]

async function mountView() {
  const wrapper = mount(ReferentielsView, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

function rows(wrapper: Awaited<ReturnType<typeof mountView>>) {
  return wrapper
    .findAll('[data-test="tree"] tbody tr')
    .map((tr) => tr.findAll('td').map((td) => td.text()))
}

describe('ReferentielsView', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  beforeEach(() => {
    vi.resetAllMocks()
    // jsdom has no matchMedia; PrimeVue's DatePicker listens to it for its layout.
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    // Nor ResizeObserver, which PrimeVue's tab list uses for its ink bar.
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    )
    setActivePinia(createPinia())
    vi.mocked(api.fetchUnites).mockResolvedValue([
      unite(1, 'DRH', 'direction', null, 'Direction des Ressources humaines'),
      unite(2, 'DRH-FOR', 'service', 1, 'Service Formation'),
      unite(3, 'DT', 'direction', null, 'Direction technique'),
    ])
    vi.mocked(api.fetchSites).mockResolvedValue(SITES)
    vi.mocked(api.fetchCategories).mockResolvedValue(CATEGORIES)
    vi.mocked(api.fetchGrades).mockResolvedValue(GRADES)
    vi.mocked(api.fetchEchelons).mockResolvedValue(ECHELONS)
    vi.mocked(api.fetchFonctions).mockResolvedValue(FONCTIONS)
    vi.mocked(api.fetchTypesContrat).mockResolvedValue(TYPES)
    vi.mocked(api.fetchTypesDocument).mockResolvedValue(TYPES_DOCUMENT)
    vi.mocked(api.fetchPiecesRequises).mockResolvedValue(PIECES)
    vi.mocked(api.fetchMotifsSortie).mockResolvedValue(MOTIFS)
    vi.mocked(api.fetchTypesSuspension).mockResolvedValue(SUSPENSIONS)
    vi.mocked(api.fetchTypesSanction).mockResolvedValue(SANCTIONS)
    vi.mocked(api.fetchTypesDistinction).mockResolvedValue(DISTINCTIONS)
    vi.mocked(api.fetchTypesAbsence).mockResolvedValue(ABSENCES)
    vi.mocked(api.fetchTypesStage).mockResolvedValue([
      {
        id: 1,
        code: 'ACA',
        nom: 'Stage académique',
        date_ouverture: '2015-01-01',
        date_fermeture: null,
      },
    ])
    vi.mocked(api.fetchJoursFeries).mockResolvedValue(FERIES)
    vi.mocked(api.fetchMajorationsHeures).mockResolvedValue([
      { id: 1, tranche: 'repos', tranche_libelle: 'Repos hebdomadaire', taux: 60, ...PERIODE },
    ])
    vi.mocked(api.fetchBanques).mockResolvedValue(BANQUES)
    vi.mocked(api.fetchParametres).mockResolvedValue(PARAMETRES)
  })

  it('shows the organisation of today as a tree', async () => {
    const wrapper = await mountView()

    expect(api.fetchUnites).toHaveBeenCalledWith({ date: localDate(new Date()) })
    expect(rows(wrapper)).toEqual([
      [
        'Direction des Ressources humaines',
        'DRH',
        'Direction',
        'Siège — Kinshasa',
        '01/01/2015',
        '—',
      ],
      ['Direction technique', 'DT', 'Direction', 'Siège — Kinshasa', '01/01/2015', '—'],
    ])

    await wrapper.get('[data-test="expand-all"]').trigger('click')
    expect(rows(wrapper).map((r) => r[1])).toEqual(['DRH', 'DRH-FOR', 'DT'])

    await wrapper.get('[data-test="collapse-all"]').trigger('click')
    expect(rows(wrapper).map((r) => r[1])).toEqual(['DRH', 'DT'])
    wrapper.unmount()
  })

  it('filters on code or name, keeping the ancestors open', async () => {
    const wrapper = await mountView()

    await wrapper.get('[data-test="search"]').setValue('formation')

    expect(rows(wrapper).map((r) => r[1])).toEqual(['DRH', 'DRH-FOR'])
    wrapper.unmount()
  })

  it('reloads the tree at the chosen date', async () => {
    const wrapper = await mountView()

    useReferentielsStore().date = new Date(2025, 5, 30)
    await flushPromises()

    expect(api.fetchUnites).toHaveBeenLastCalledWith({ date: '2025-06-30' })
    wrapper.unmount()
  })

  it('shows an error when the organisation cannot be loaded', async () => {
    vi.mocked(api.fetchUnites).mockRejectedValue(new Error('API responded with HTTP 502'))

    const wrapper = await mountView()

    expect(wrapper.get('[data-test="error"]').text()).toContain('HTTP 502')
    wrapper.unmount()
  })

  it('lists the sites and asks for closed ones on request', async () => {
    useReferentielsStore().onglet = 'sites'
    const wrapper = await mountView()

    expect(api.fetchSites).toHaveBeenCalledWith({ toutes: false })
    const cells = wrapper
      .findAll('[data-test="sites"] tbody tr')
      .map((tr) => tr.findAll('td').map((td) => td.text()))
    expect(cells).toEqual([
      ['KIN', 'Siège — Kinshasa', 'Kinshasa', 'Siège', 'Ouvert'],
      ['LUB', 'Lubumbashi', 'Lubumbashi', '', 'Ouvert'],
    ])

    useReferentielsStore().sitesFermes = true
    await flushPromises()
    expect(api.fetchSites).toHaveBeenLastCalledWith({ toutes: true })
    wrapper.unmount()
  })

  it('offers no action that changes data', async () => {
    const wrapper = await mountView()

    const labels = wrapper.findAll('button').map((b) => b.attributes('aria-label') ?? b.text())
    expect(labels.join(' ')).not.toMatch(/ajouter|créer|supprimer|modifier|enregistrer|fermer/i)
    wrapper.unmount()
  })

  describe('classification tab', () => {
    function grid(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="classification"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'classification'
    })

    it('shows the grid of today, highest catégorie first', async () => {
      const wrapper = await mountView()

      const today = { date: localDate(new Date()) }
      expect(api.fetchCategories).toHaveBeenCalledWith(today)
      expect(api.fetchGrades).toHaveBeenCalledWith(today)
      expect(api.fetchEchelons).toHaveBeenCalledWith(today)
      expect(api.fetchUnites).not.toHaveBeenCalled()
      expect(grid(wrapper)).toEqual([
        ['Cadres de direction', 'CD', 'Catégorie', '4', '01/01/2015', '—'],
        ['Agents de maîtrise', 'AM', 'Catégorie', '2', '01/01/2015', '—'],
      ])

      await wrapper.get('[data-test="classification-expand-all"]').trigger('click')
      expect(grid(wrapper).map((r) => [r[0], r[2]])).toEqual([
        ['Cadres de direction', 'Catégorie'],
        ['Directeur', 'Grade'],
        ['Échelon 1', 'Échelon'],
        ['Échelon 2', 'Échelon'],
        ['Agents de maîtrise', 'Catégorie'],
        ['Agent de maîtrise', 'Grade'],
      ])

      await wrapper.get('[data-test="classification-collapse-all"]').trigger('click')
      expect(grid(wrapper)).toHaveLength(2)
      wrapper.unmount()
    })

    it('filters on a grade code, keeping its catégorie and its échelons', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="classification-search"]').setValue('dir')

      expect(grid(wrapper).map((r) => r[0])).toEqual([
        'Cadres de direction',
        'Directeur',
        'Échelon 1',
        'Échelon 2',
      ])
      wrapper.unmount()
    })

    it('reloads the grid at the chosen date, leaving the organisation date alone', async () => {
      const wrapper = await mountView()
      const store = useReferentielsStore()

      store.classification.date = new Date(2024, 11, 31)
      await flushPromises()

      for (const fetch of [api.fetchCategories, api.fetchGrades, api.fetchEchelons]) {
        expect(fetch).toHaveBeenLastCalledWith({ date: '2024-12-31' })
      }
      expect(localDate(store.date)).toBe(localDate(new Date()))
      wrapper.unmount()
    })

    it('shows an error when the grid cannot be loaded', async () => {
      vi.mocked(api.fetchGrades).mockRejectedValue(new Error('API responded with HTTP 502'))

      const wrapper = await mountView()

      expect(wrapper.get('[data-test="classification-error"]').text()).toContain('HTTP 502')
      expect(grid(wrapper).join(' ')).toContain('Aucune catégorie à cette date.')
      wrapper.unmount()
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()

      const labels = wrapper.findAll('button').map((b) => b.attributes('aria-label') ?? b.text())
      expect(labels.join(' ')).not.toMatch(/ajouter|créer|supprimer|modifier|enregistrer|fermer/i)
      wrapper.unmount()
    })
  })

  describe('fonctions tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="fonctions"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'fonctions'
    })

    it('comes after the classification tab', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(0, 4)).toEqual(['Organisation', 'Sites', 'Classification', 'Fonctions'])
    })

    it('lists the fonctions of today, in the order of the API, with their nature', async () => {
      const wrapper = await mountView()

      expect(api.fetchFonctions).toHaveBeenCalledWith({ date: localDate(new Date()) })
      expect(table(wrapper)).toEqual([
        ['CS', 'Chef de service', 'Responsabilité', 'Chef de service', '01/01/2015', '—'],
        ['CE', 'Analyste régulation', 'Exécution', '—', '01/01/2024', '—'],
        ['JUR', 'Juriste', 'Exécution', '—', '01/01/2015', '—'],
      ])
      expect(wrapper.find('[data-test="fonctions"] .p-tag').exists()).toBe(true)
    })

    it('filters on code or name', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="fonctions-search"]').setValue('regulation')
      expect(table(wrapper).map((row) => row[0])).toEqual(['CE'])

      await wrapper.get('[data-test="fonctions-search"]').setValue('pilote')
      expect(wrapper.get('[data-test="fonctions"]').text()).toContain(
        'Aucune fonction ne correspond à cette recherche.',
      )
    })

    it('reloads at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.fonctions.date = new Date(2023, 11, 31)
      await flushPromises()

      expect(api.fetchFonctions).toHaveBeenLastCalledWith({ date: '2023-12-31' })
      expect(localDate(store.date)).toBe(localDate(new Date()))
      expect(localDate(store.classification.date)).toBe(localDate(new Date()))
    })

    it('shows an error when the fonctions cannot be loaded', async () => {
      vi.mocked(api.fetchFonctions).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="fonctions-error"]').text()).toContain('HTTP 502')
      expect(table(wrapper)).toEqual([['Aucune fonction à cette date.']])
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()
      const panel = wrapper.get('[data-test="fonctions"]')
      expect(panel.findAll('button')).toHaveLength(0)
    })
  })

  describe('contract types tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="types-contrat"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'typesContrat'
    })

    it('comes after the fonctions tab', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(0, 5)).toEqual([
        'Organisation',
        'Sites',
        'Classification',
        'Fonctions',
        'Types de contrat',
      ])
    })

    it('lists the types of today with their rules as Oui or Non', async () => {
      const wrapper = await mountView()

      expect(api.fetchTypesContrat).toHaveBeenCalledWith({ date: localDate(new Date()) })
      expect(table(wrapper)).toEqual([
        ['CDD', 'Contrat à durée déterminée', 'Oui', 'Oui', '01/01/2015', '—'],
        ['CDI', 'Contrat à durée indéterminée', 'Non', 'Oui', '01/01/2015', '—'],
        ['STG', 'Stage', 'Oui', 'Non', '01/01/2015', '—'],
      ])
    })

    it('filters on code or name, ignoring accents', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="types-contrat-search"]').setValue('indetermin')
      expect(table(wrapper).map((row) => row[0])).toEqual(['CDI'])

      await wrapper.get('[data-test="types-contrat-search"]').setValue('pilote')
      expect(wrapper.get('[data-test="types-contrat"]').text()).toContain(
        'Aucun type ne correspond à cette recherche.',
      )
    })

    it('reloads at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.typesContrat.date = new Date(2022, 5, 1)
      await flushPromises()

      expect(api.fetchTypesContrat).toHaveBeenLastCalledWith({ date: '2022-06-01' })
      expect(localDate(store.fonctions.date)).toBe(localDate(new Date()))
      expect(localDate(store.classification.date)).toBe(localDate(new Date()))
    })

    it('shows an error when the types cannot be loaded', async () => {
      vi.mocked(api.fetchTypesContrat).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="types-contrat-error"]').text()).toContain('HTTP 502')
      expect(table(wrapper)).toEqual([['Aucun type de contrat à cette date.']])
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()
      expect(wrapper.get('[data-test="types-contrat"]').findAll('button')).toHaveLength(0)
    })
  })

  describe('documents tab', () => {
    function tree(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="pieces"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'pieces'
    })

    it('comes after the contract types tab', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(4, 6)).toEqual(['Types de contrat', 'Pièces justificatives'])
    })

    it('lists every event of today with its count, and opens to its documents', async () => {
      const wrapper = await mountView()

      const today = { date: localDate(new Date()) }
      expect(api.fetchTypesDocument).toHaveBeenCalledWith(today)
      expect(api.fetchPiecesRequises).toHaveBeenCalledWith(today)
      const rows = tree(wrapper)
      expect(rows).toHaveLength(17)
      expect(rows[0]).toEqual(['Engagement', '', '1 pièce', '', ''])
      expect(rows.find((r) => r[0] === 'Sortie')).toEqual([
        'Sortie',
        '',
        'Aucune pièce exigée',
        '',
        '',
      ])

      await wrapper.get('[data-test="pieces-expand-all"]').trigger('click')
      const expanded = tree(wrapper)
      expect(expanded[1]).toEqual(['Contrat signé', 'CTR', 'Obligatoire', '01/01/2015', '—'])
      expect(expanded.find((r) => r[1] === 'DEC' && r[2] === 'Facultative')).toBeTruthy()

      await wrapper.get('[data-test="pieces-collapse-all"]').trigger('click')
      expect(tree(wrapper)).toHaveLength(17)
    })

    it('filters on a document, keeping the events that require it', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="pieces-search"]').setValue('décision')
      expect(tree(wrapper).map((r) => r[0])).toEqual([
        'Promotion',
        'Décision',
        'Formation',
        'Décision',
      ])
    })

    it('reloads at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.pieces.date = new Date(2023, 5, 1)
      await flushPromises()

      expect(api.fetchPiecesRequises).toHaveBeenLastCalledWith({ date: '2023-06-01' })
      expect(api.fetchTypesDocument).toHaveBeenLastCalledWith({ date: '2023-06-01' })
      expect(localDate(store.typesContrat.date)).toBe(localDate(new Date()))
    })

    it('shows an error, and no event rows, when the lists cannot be loaded', async () => {
      vi.mocked(api.fetchPiecesRequises).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="pieces-error"]').text()).toContain('HTTP 502')
      expect(tree(wrapper)).toEqual([['Aucune pièce à afficher.']])
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()
      const labels = wrapper.findAll('button').map((b) => b.text())
      expect(labels.filter((l) => /ajouter|modifier|supprimer|enregistrer/i.test(l))).toEqual([])
    })
  })

  describe('exit and suspension tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>, name: string) {
      return wrapper
        .findAll(`[data-test="${name}"] tbody tr`)
        .map((tr) => tr.findAll('td').map((td) => td.text().replace(/\s+/g, ' ')))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'sorties'
    })

    it('comes after the documents tab', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(5, 7)).toEqual(['Pièces justificatives', 'Sorties et suspensions'])
    })

    it('lists the reasons and the positions of today with their rules', async () => {
      const wrapper = await mountView()

      const today = { date: localDate(new Date()) }
      expect(api.fetchMotifsSortie).toHaveBeenCalledWith(today)
      expect(api.fetchTypesSuspension).toHaveBeenCalledWith(today)
      expect(table(wrapper, 'motifs')).toEqual([
        ['DCD', 'Décès Décès', 'Agents', 'ADC — Acte de décès', '01/01/2015', '—'],
        // One tag per population, spaced by CSS: the text runs together.
        ['DEM', 'Démission', 'AgentsStagiaires', 'LDM — Lettre de démission', '01/01/2015', '—'],
        [
          'RET-ANC',
          'Retraite pour ancienneté Retraite',
          'Agents',
          'DRT — Décision de retraite',
          '01/01/2015',
          '—',
        ],
      ])
      expect(table(wrapper, 'suspensions')).toEqual([
        [
          'DETA',
          'Détachement',
          'Détachement',
          'DEC — Décision',
          'Oui',
          'Fixée par la décision',
          'Sans limite',
          '01/01/2015',
          '—',
        ],
        [
          'DISPO',
          'Mise en disponibilité',
          'Mise en disponibilité',
          'DEC — Décision',
          'Non',
          '24 mois',
          '1',
          '01/01/2015',
          '—',
        ],
      ])
    })

    it('filters both tables on code, name or document', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="sorties-search"]').setValue('décision')
      expect(table(wrapper, 'motifs').map((r) => r[0])).toEqual(['RET-ANC'])
      expect(table(wrapper, 'suspensions').map((r) => r[0])).toEqual(['DETA', 'DISPO'])

      await wrapper.get('[data-test="sorties-search"]').setValue('demission')
      expect(table(wrapper, 'motifs').map((r) => r[0])).toEqual(['DEM'])
      expect(table(wrapper, 'suspensions')).toEqual([
        ['Aucune position ne correspond à cette recherche.'],
      ])
    })

    it('reloads both lists at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.sorties.date = new Date(2014, 11, 31)
      await flushPromises()

      expect(api.fetchMotifsSortie).toHaveBeenLastCalledWith({ date: '2014-12-31' })
      expect(api.fetchTypesSuspension).toHaveBeenLastCalledWith({ date: '2014-12-31' })
      expect(localDate(store.pieces.date)).toBe(localDate(new Date()))
    })

    it('shows each error on its own table, keeping the other list', async () => {
      vi.mocked(api.fetchTypesSuspension).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="suspensions-error"]').text()).toContain('HTTP 502')
      expect(wrapper.find('[data-test="motifs-error"]').exists()).toBe(false)
      expect(table(wrapper, 'suspensions')).toEqual([
        ['Aucune position de suspension à cette date.'],
      ])
      expect(table(wrapper, 'motifs')).toHaveLength(3)
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()
      expect(wrapper.get('[data-test="motifs"]').findAll('button')).toHaveLength(0)
      expect(wrapper.get('[data-test="suspensions"]').findAll('button')).toHaveLength(0)
    })
  })

  describe('sanction and distinction tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>, name: string) {
      return wrapper
        .findAll(`[data-test="${name}"] tbody tr`)
        .map((tr) => tr.findAll('td').map((td) => td.text().replace(/\s+/g, ' ').trim()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'sanctions'
    })

    it('comes after the exit and suspension tab', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(6, 8)).toEqual(['Sorties et suspensions', 'Sanctions et distinctions'])
    })

    it('lists the types of today with their pay rules', async () => {
      const wrapper = await mountView()

      const today = { date: localDate(new Date()) }
      expect(api.fetchTypesSanction).toHaveBeenCalledWith(today)
      expect(api.fetchTypesDistinction).toHaveBeenCalledWith(today)
      expect(table(wrapper, 'types-sanction')).toEqual([
        ['BLA', 'Blâme', 'DEC — Décision', '01/01/2015', '—'],
        ['MAP', 'Mise à pied RetenueAvec période', 'DEC — Décision', '01/01/2015', '—'],
      ])
      expect(table(wrapper, 'types-distinction')).toEqual([
        ['PRX', 'Prime exceptionnelle Avec montant', 'DEC — Décision', '01/01/2015', '—'],
      ])
    })

    it('filters both tables and reloads them at the chosen date', async () => {
      const wrapper = await mountView()
      await wrapper.get('[data-test="sanctions-search"]').setValue('blame')
      expect(table(wrapper, 'types-sanction').map((r) => r[0])).toEqual(['BLA'])
      expect(table(wrapper, 'types-distinction')).toEqual([
        ['Aucun type ne correspond à cette recherche.'],
      ])

      const store = useReferentielsStore()
      store.sanctions.date = new Date(2014, 11, 31)
      await flushPromises()
      expect(api.fetchTypesSanction).toHaveBeenLastCalledWith({ date: '2014-12-31' })
      expect(api.fetchTypesDistinction).toHaveBeenLastCalledWith({ date: '2014-12-31' })
      expect(localDate(store.sorties.date)).toBe(localDate(new Date()))
    })

    it('shows each error on its own table', async () => {
      vi.mocked(api.fetchTypesDistinction).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()
      expect(wrapper.get('[data-test="types-distinction-error"]').text()).toContain('HTTP 502')
      expect(wrapper.find('[data-test="types-sanction-error"]').exists()).toBe(false)
      expect(table(wrapper, 'types-sanction')).toHaveLength(2)
    })
  })

  describe('absences tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="absences"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'absences'
    })

    it('comes between the sanction and distinction tab and the holidays', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(7, 10)).toEqual(['Sanctions et distinctions', 'Absences', 'Jours fériés'])
    })

    it('lists the types of today with their pay effect, piece, maximum duration and rules', async () => {
      const wrapper = await mountView()

      expect(api.fetchTypesAbsence).toHaveBeenCalledWith({ date: localDate(new Date()) })
      expect(table(wrapper)).toEqual([
        ['CA', 'Congé annuel Compte sur le congé', 'Rémunérée', '—', '—', '01/01/2015', '—'],
        [
          'MAL',
          'Congé de maladie Nature : maladieAbsentéisme',
          'Transport non versé',
          'CMD — Certificat médical',
          '6 mois',
          '01/01/2015',
          '—',
        ],
        [
          'INJ',
          'Absence injustifiée AbsentéismeSans validation',
          'Non rémunérée',
          '—',
          '3 jours',
          '01/01/2015',
          '—',
        ],
      ])
      const effets = wrapper.findAll('[data-test="absences-effet"]')
      expect(effets[0]!.classes()).toContain('p-tag-success')
      expect(effets[1]!.classes()).toContain('p-tag-warn')
      expect(effets[2]!.classes()).toContain('p-tag-danger')
    })

    it('filters on code, name or piece', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="absences-search"]').setValue('certificat')
      expect(table(wrapper).map((row) => row[0])).toEqual(['MAL'])
      await wrapper.get('[data-test="absences-search"]').setValue('injustifiee')
      expect(table(wrapper).map((row) => row[0])).toEqual(['INJ'])
      await wrapper.get('[data-test="absences-search"]').setValue('mission')
      expect(table(wrapper)).toEqual([['Aucun type ne correspond à cette recherche.']])
    })

    it('reloads at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.absences.date = new Date(2014, 11, 31)
      await flushPromises()

      expect(api.fetchTypesAbsence).toHaveBeenLastCalledWith({ date: '2014-12-31' })
      expect(localDate(store.banques.date)).toBe(localDate(new Date()))
    })

    it('shows an error when the types cannot be loaded', async () => {
      vi.mocked(api.fetchTypesAbsence).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="absences-error"]').text()).toContain('HTTP 502')
      expect(table(wrapper)).toEqual([["Aucun type d'absence à cette date."]])
    })
  })

  describe('holidays tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="feries"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'feries'
    })

    it('lists the holidays of today in calendar order, every year or one year only', async () => {
      const wrapper = await mountView()

      expect(api.fetchJoursFeries).toHaveBeenCalledWith({ date: localDate(new Date()) })
      expect(table(wrapper)).toEqual([
        ['1 janvier', 'Nouvel an', 'Chaque année', '01/01/2015', '—'],
        ['13 avril', 'Deuil national', '2026', '01/01/2015', '—'],
        ['30 juin', 'Indépendance', 'Chaque année', '01/01/2015', '—'],
      ])
    })

    it('filters on name or month, ignoring accents', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="feries-search"]').setValue('independance')
      expect(table(wrapper).map((row) => row[1])).toEqual(['Indépendance'])
      await wrapper.get('[data-test="feries-search"]').setValue('avril')
      expect(table(wrapper).map((row) => row[1])).toEqual(['Deuil national'])
    })
  })

  describe('overtime tab', () => {
    it('lists the four bands in order, with "Non renseigné" without a rate', async () => {
      useReferentielsStore().onglet = 'majorations'
      const wrapper = await mountView()

      const rows = wrapper
        .findAll('[data-test="majorations"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
      expect(rows.map((row) => [row[0], row[2]])).toEqual([
        ['Jour ouvrable', 'Non renseigné'],
        ['Nuit', 'Non renseigné'],
        ['Repos hebdomadaire', '60 %'],
        ['Jour férié', 'Non renseigné'],
      ])
    })
  })

  describe('internship types tab', () => {
    it('lists the types open today', async () => {
      useReferentielsStore().onglet = 'typesStage'
      const wrapper = await mountView()

      expect(api.fetchTypesStage).toHaveBeenCalledWith({ date: localDate(new Date()) })
      const cells = wrapper.findAll('[data-test="types-stage"] tbody td').map((td) => td.text())
      expect(cells).toEqual(['ACA', 'Stage académique', '01/01/2015', '—'])
    })
  })

  describe('banks tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="banques"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'banques'
    })

    it('comes after the internship types tab', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs.slice(10, 13)).toEqual(['Heures supplémentaires', 'Types de stage', 'Banques'])
    })

    it('lists the banks of today with their SWIFT/BIC, or a dash', async () => {
      const wrapper = await mountView()

      expect(api.fetchBanques).toHaveBeenCalledWith({ date: localDate(new Date()) })
      expect(table(wrapper)).toEqual([
        ['BCF', 'Banque Commerciale du Fleuve', 'BCFLCDKI', '01/01/2015', '—'],
        ['TRC', 'Trésor Crédit', '—', '01/01/2015', '—'],
        ['UBK', 'Union Bank Kivu-Kasaï', 'UBKKCDKI', '01/01/2022', '—'],
      ])
    })

    it('filters on code, name or SWIFT/BIC', async () => {
      const wrapper = await mountView()

      await wrapper.get('[data-test="banques-search"]').setValue('ubkk')
      expect(table(wrapper).map((row) => row[0])).toEqual(['UBK'])
      await wrapper.get('[data-test="banques-search"]').setValue('tresor')
      expect(table(wrapper).map((row) => row[0])).toEqual(['TRC'])
      await wrapper.get('[data-test="banques-search"]').setValue('pilote')
      expect(wrapper.get('[data-test="banques"]').text()).toContain(
        'Aucune banque ne correspond à cette recherche.',
      )
    })

    it('reloads at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.banques.date = new Date(2021, 11, 31)
      await flushPromises()

      expect(api.fetchBanques).toHaveBeenLastCalledWith({ date: '2021-12-31' })
      expect(localDate(store.sorties.date)).toBe(localDate(new Date()))
    })

    it('shows an error when the banks cannot be loaded', async () => {
      vi.mocked(api.fetchBanques).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="banques-error"]').text()).toContain('HTTP 502')
      expect(table(wrapper)).toEqual([['Aucune banque à cette date.']])
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()
      expect(wrapper.get('[data-test="banques"]').findAll('button')).toHaveLength(0)
    })
  })

  describe('parameters tab', () => {
    function table(wrapper: Awaited<ReturnType<typeof mountView>>) {
      return wrapper
        .findAll('[data-test="parametres"] tbody tr')
        .map((tr) => tr.findAll('td').map((td) => td.text()))
    }

    beforeEach(() => {
      useReferentielsStore().onglet = 'parametres'
    })

    it('comes after the banks tab, before the validation circuits and alerts', async () => {
      const wrapper = await mountView()
      const tabs = wrapper.findAll('[role="tab"]').map((tab) => tab.text())
      expect(tabs).toHaveLength(17)
      expect(tabs.slice(-5)).toEqual([
        'Banques',
        'Paramètres',
        'Modèles de documents',
        'Circuits de validation',
        'Alertes',
      ])
    })

    it('lists every parameter of today, in order, with "Non renseigné" when missing', async () => {
      const wrapper = await mountView()

      expect(api.fetchParametres).toHaveBeenCalledWith({ date: localDate(new Date()) })
      expect(table(wrapper)).toEqual([
        ['Âge limite des enfants à charge', '25 ans', '01/01/2015', '—'],
        ["Nombre maximal d'enfants pris en charge", 'Non renseigné', '', ''],
        ['Âge de la retraite', '65 ans', '01/01/2015', '—'],
        ['Durée de carrière avant la retraite', 'Non renseigné', '', ''],
        ["Taille maximale d'une pièce justificative", 'Non renseigné', '', ''],
        ['Jours de congé acquis par mois de service', 'Non renseigné', '', ''],
        ["Années d'ancienneté pour un jour de congé en plus", 'Non renseigné', '', ''],
        ['Congés de maladie en 12 mois avant une alerte', 'Non renseigné', '', ''],
        ["Jours de paie d'un mois complet", 'Non renseigné', '', ''],
        ["Heures de travail d'un jour de paie", 'Non renseigné', '', ''],
        ['Début de la nuit, pour les heures supplémentaires', 'Non renseigné', '', ''],
        ['Fin de la nuit, pour les heures supplémentaires', 'Non renseigné', '', ''],
        ["Plafond mensuel d'heures supplémentaires", 'Non renseigné', '', ''],
        ["Validité d'un bon de soins", 'Non renseigné', '', ''],
        ["Facture de soins : seuil d'approbation", 'Non renseigné', '', ''],
        ["Soins : quote-part de l'agent", 'Non renseigné', '', ''],
      ])
    })

    it('reloads at the chosen date, leaving the other dates alone', async () => {
      await mountView()
      const store = useReferentielsStore()

      store.parametres.date = new Date(2019, 5, 1)
      await flushPromises()

      expect(api.fetchParametres).toHaveBeenLastCalledWith({ date: '2019-06-01' })
      expect(localDate(store.banques.date)).toBe(localDate(new Date()))
    })

    it('shows an error, and no rows, when the values cannot be loaded', async () => {
      vi.mocked(api.fetchParametres).mockRejectedValue(new Error('HTTP 502'))
      const wrapper = await mountView()

      expect(wrapper.get('[data-test="parametres-error"]').text()).toContain('HTTP 502')
      expect(table(wrapper)).toEqual([['Aucun paramètre à afficher.']])
    })

    it('offers no action that changes data', async () => {
      const wrapper = await mountView()
      expect(wrapper.get('[data-test="parametres"]').findAll('button')).toHaveLength(0)
    })
  })

  describe('editing', () => {
    function signIn(...permissions: string[]) {
      useAuthStore().user = {
        id: 1,
        username: 'editeur',
        first_name: '',
        last_name: '',
        email: '',
        groups: ['Gestion de carrière'],
        permissions,
        agent: null,
        recoit_alertes: false,
        resume_quotidien: true,
        inactivite: 30,
      }
    }

    const CARRIERE = [
      'fonction',
      'typecontrat',
      'motifsortie',
      'typesuspension',
      'typesanction',
      'typedistinction',
      'parametre',
      'site',
      'uniteorganisationnelle',
      'categorie',
      'grade',
      'echelon',
      'typedocument',
      'piecerequise',
      'typeabsence',
    ].flatMap((m) => [`referentiels.add_${m}`, `referentiels.change_${m}`])
    const REMUNERATION = ['referentiels.add_banque', 'referentiels.change_banque']

    it('shows no edit action to a reader', async () => {
      signIn()
      for (const onglet of [
        'organisation',
        'sites',
        'classification',
        'fonctions',
        'typesContrat',
        'pieces',
        'sorties',
        'sanctions',
        'absences',
        'banques',
        'parametres',
      ]) {
        useReferentielsStore().onglet = onglet as never
        const wrapper = await mountView()
        const actions = wrapper.findAll(
          '[data-test$="-ajouter"], [data-test="ligne-actions"], [data-test^="ajouter-"]',
        )
        expect(actions.map(() => onglet)).toEqual([])
        wrapper.unmount()
      }
    })

    it('shows Ajouter and a row menu to an editor, and reloads after a save', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'fonctions'
      vi.mocked(editionApi.creer).mockResolvedValue({ id: 99 })
      const wrapper = await mountView()

      expect(wrapper.findAll('[data-test="ligne-actions"]')).toHaveLength(FONCTIONS.length)
      await wrapper.get('[data-test="fonctions-ajouter"]').trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('Ajouter une fonction')
      await wrapper.get('[data-test="champ-code"]').setValue('CPT')
      await wrapper.get('[data-test="champ-nom"]').setValue('Comptable')
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()

      expect(editionApi.creer).toHaveBeenCalledWith(
        'fonctions',
        expect.objectContaining({ code: 'CPT' }),
      )
      expect(api.fetchFonctions).toHaveBeenCalledTimes(2)
    })

    it('offers Corriger, Remplacer and Fermer on an open row', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'typesContrat'
      const wrapper = await mountView()
      await wrapper.findAll('[data-test="ligne-actions"]')[0]!.trigger('click')
      await flushPromises()
      const items = wrapper.findAll('[data-test="ligne-menu"] .p-menu-item').map((i) => i.text())
      expect(items).toEqual(['Corriger', 'Remplacer à une date', 'Fermer'])
    })

    it('follows the bank permissions on the Banques tab, and the others elsewhere', async () => {
      signIn(...REMUNERATION)
      useReferentielsStore().onglet = 'banques'
      let wrapper = await mountView()
      expect(wrapper.find('[data-test="banques-ajouter"]').exists()).toBe(true)
      wrapper.unmount()

      useReferentielsStore().onglet = 'fonctions'
      wrapper = await mountView()
      expect(wrapper.find('[data-test="fonctions-ajouter"]').exists()).toBe(false)
      wrapper.unmount()

      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'banques'
      wrapper = await mountView()
      expect(wrapper.find('[data-test="banques-ajouter"]').exists()).toBe(false)
    })

    it('gives each table of Sorties et suspensions its own actions', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'sorties'
      const wrapper = await mountView()
      expect(wrapper.find('[data-test="motifs-ajouter"]').exists()).toBe(true)
      expect(wrapper.find('[data-test="suspensions-ajouter"]').exists()).toBe(true)
      expect(wrapper.findAll('[data-test="ligne-actions"]')).toHaveLength(
        MOTIFS.length + SUSPENSIONS.length,
      )
    })

    it('gives each table of Sanctions et distinctions its own actions', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'sanctions'
      const wrapper = await mountView()
      expect(wrapper.find('[data-test="types-sanction-ajouter"]').exists()).toBe(true)
      expect(wrapper.find('[data-test="types-distinction-ajouter"]').exists()).toBe(true)
      expect(wrapper.findAll('[data-test="ligne-actions"]')).toHaveLength(
        SANCTIONS.length + DISTINCTIONS.length,
      )
    })

    it('adds an absence type with its pay effect, and no piece or duration', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'absences'
      vi.mocked(editionApi.creer).mockResolvedValue({ id: 99 })
      const wrapper = await mountView()

      expect(wrapper.findAll('[data-test="ligne-actions"]')).toHaveLength(ABSENCES.length)
      await wrapper.get('[data-test="absences-ajouter"]').trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain("Ajouter un type d'absence")
      await wrapper.get('[data-test="champ-code"]').setValue('FOR')
      await wrapper.get('[data-test="champ-nom"]').setValue('Formation')
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()

      expect(editionApi.creer).toHaveBeenCalledWith(
        'types-absence',
        expect.objectContaining({
          code: 'FOR',
          nom: 'Formation',
          nature: 'ordinaire',
          effet_paie: 'remuneree',
          avec_validation: true,
          compte_conge: false,
        }),
      )
      expect(api.fetchTypesAbsence).toHaveBeenCalledTimes(2)
    })

    it('offers to add a value for a parameter with none at the date', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'parametres'
      vi.mocked(editionApi.creer).mockResolvedValue({})
      const wrapper = await mountView()

      expect(wrapper.findAll('[data-test="ligne-actions"]')).toHaveLength(2)
      await wrapper.get('[data-test="ajouter-enfants_max"]').trigger('click')
      await flushPromises()
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()
      expect(vi.mocked(editionApi.creer).mock.calls[0]![1]).toMatchObject({ cle: 'enfants_max' })
    })

    it('offers Ajouter and the row menu on sites, without Remplacer', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'sites'
      const wrapper = await mountView()
      expect(wrapper.find('[data-test="sites-ajouter"]').exists()).toBe(true)
      await wrapper.findAll('[data-test="ligne-actions"]')[0]!.trigger('click')
      await flushPromises()
      const items = wrapper.findAll('[data-test="ligne-menu"] .p-menu-item').map((i) => i.text())
      expect(items).toEqual(['Corriger', 'Fermer'])
    })

    it('adds a direction, or a sub-unit with its parent, site and next type', async () => {
      signIn(...CARRIERE)
      vi.mocked(editionApi.creer).mockResolvedValue({ id: 50 })
      const wrapper = await mountView()

      expect(wrapper.find('[data-test="unites-ajouter"]').exists()).toBe(true)
      await wrapper.get('[data-test="expand-all"]').trigger('click')
      const sous = wrapper.findAll('[data-test="ajouter-sous"]')
      expect(sous).toHaveLength(3) // two directions and a service: each has a level below
      await sous[0]!.trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('Ajouter une unité')
      await wrapper.get('[data-test="champ-code"]').setValue('DRH-NEW')
      await wrapper.get('[data-test="champ-nom"]').setValue('Département nouveau')
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()

      expect(editionApi.creer).toHaveBeenCalledWith(
        'unites',
        expect.objectContaining({ type: 'departement', parent: 1, site_id: SITE.id }),
      )
      // The tree, the dialog's parent choices, then the reload after saving.
      expect(api.fetchUnites).toHaveBeenCalledTimes(3)
    })

    it('keeps the opened units open after a save that gives them new ids', async () => {
      signIn(...CARRIERE)
      const store = useReferentielsStore()
      store.expanded = { '1': true }
      vi.mocked(editionApi.creer).mockResolvedValue({ id: 50 })
      const wrapper = await mountView()
      vi.mocked(api.fetchUnites).mockResolvedValue([
        unite(11, 'DRH', 'direction', null, 'Direction des ressources humaines'),
        unite(12, 'DRH-FOR', 'service', 11, 'Service Formation'),
        unite(3, 'DT', 'direction', null, 'Direction technique'),
      ])
      await wrapper.get('[data-test="unites-ajouter"]').trigger('click')
      await flushPromises()
      await wrapper.get('[data-test="champ-code"]').setValue('DG')
      await wrapper.get('[data-test="champ-nom"]').setValue('Direction générale')
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()
      expect(store.expanded).toEqual({ '11': true })
    })

    it('adds a grade under a catégorie and an échelon under a grade, numbered next', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'classification'
      vi.mocked(editionApi.creer).mockResolvedValue({ id: 70 })
      const wrapper = await mountView()

      expect(wrapper.find('[data-test="categories-ajouter"]').exists()).toBe(true)
      await wrapper.get('[data-test="classification-expand-all"]').trigger('click')
      const sous = wrapper.findAll('[data-test="ajouter-sous"]')
      // Two catégories and two grades can have children; échelons cannot.
      expect(sous).toHaveLength(4)

      const directeur = sous.find((b) => b.attributes('aria-label')?.endsWith('à DIR'))!
      expect(directeur.attributes('aria-label')).toBe('Ajouter un échelon à DIR')
      await directeur.trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('Ajouter un échelon')
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()
      expect(editionApi.creer).toHaveBeenCalledWith(
        'echelons',
        expect.objectContaining({ grade: 1, numero: 3 }),
      )
      expect(api.fetchEchelons).toHaveBeenCalledTimes(2)
    })

    it('corrects an échelon from its own row, with its grade fixed', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'classification'
      const wrapper = await mountView()
      await wrapper.get('[data-test="classification-expand-all"]').trigger('click')
      const echelonRow = wrapper
        .findAll('[data-test="classification"] tbody tr')
        .find((tr) => tr.text().includes('Échelon 2'))!
      await echelonRow.get('[data-test="ligne-actions"]').trigger('click')
      await flushPromises()
      await wrapper.findAll('[data-test="ligne-menu"] .p-menu-item-content')[0]!.trigger('click')
      await flushPromises()
      expect(wrapper.get('[data-test="edition-ligne"]').text()).toBe('DIR — Échelon 2')
      expect(wrapper.get('[data-test="champ-grade"]').classes()).toContain('p-disabled')
    })

    it('adds a required document under an event, and lists the document types to edit', async () => {
      signIn(...CARRIERE)
      useReferentielsStore().onglet = 'pieces'
      vi.mocked(editionApi.creer).mockResolvedValue({ id: 80 })
      const wrapper = await mountView()

      const types = wrapper.findAll('[data-test="types-document"] tbody tr').map((tr) =>
        tr
          .findAll('td')
          .map((td) => td.text())
          .slice(0, 2),
      )
      expect(types).toEqual([
        ['CTR', 'Contrat signé'],
        ['DEC', 'Décision'],
      ])
      expect(wrapper.find('[data-test="types-document-ajouter"]').exists()).toBe(true)
      expect(
        wrapper.get('[data-test="types-document"]').findAll('[data-test="ligne-actions"]'),
      ).toHaveLength(2)

      const sous = wrapper.findAll('[data-test="ajouter-sous"]')
      expect(sous).toHaveLength(17) // one per event kind
      const mariage = sous.find((b) => b.attributes('aria-label')?.endsWith('Mariage'))!
      await mariage.trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('Ajouter une pièce exigée')
      await wrapper.get('[data-test="edition-dialog"] form').trigger('submit')
      await flushPromises()
      expect(editionApi.creer).toHaveBeenCalledWith(
        'pieces-requises',
        expect.objectContaining({ evenement: 'mariage', obligatoire: true }),
      )
      expect(api.fetchPiecesRequises).toHaveBeenCalledTimes(2)
    })

    it('shows the document types to readers, without actions', async () => {
      signIn()
      useReferentielsStore().onglet = 'pieces'
      const wrapper = await mountView()
      expect(wrapper.findAll('[data-test="types-document"] tbody tr')).toHaveLength(2)
      expect(wrapper.find('[data-test="types-document-ajouter"]').exists()).toBe(false)
    })
  })
})
