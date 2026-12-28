import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/agents'
import * as affectationsApi from '@/features/agents/api/affectations'
import * as interimsApi from '@/features/agents/api/interims'
import * as sortieApi from '@/features/agents/api/sortie'
import * as suspensionsApi from '@/features/agents/api/suspensions'
import * as classementsApi from '@/features/agents/api/classements'
import * as evenementsApi from '@/features/agents/api/evenements'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as referentiels from '@/features/referentiels/api/referentiels'
import * as validationsApi from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import AgentSummaryView from '../AgentSummaryView.vue'

vi.mock('@/features/agents/api/agents')
vi.mock('@/features/agents/api/classements')
vi.mock('@/features/agents/api/affectations')
vi.mock('@/features/agents/api/interims')
vi.mock('@/features/agents/api/suspensions')
vi.mock('@/features/agents/api/sortie')
vi.mock('@/features/agents/api/evenements')
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/features/validations/api/validations')

const AGENT: api.AgentDetail = {
  id: 7,
  matricule: 'ARPTC/0001/2008',
  nom: 'Mukendi',
  postnom: 'Kasongo',
  prenom: 'Patrick',
  sexe: 'M',
  sexe_libelle: 'Masculin',
  date_naissance: '1985-03-14',
  lieu_naissance: 'Kinshasa',
  nationalite: 'Congolaise',
  statut: 'actif',
  statut_libelle: 'En activité',
  affectation_actuelle: {
    id: 2,
    unite: 3,
    unite_code: 'SCAR',
    unite_nom: 'Service carrière',
    fonction: 4,
    fonction_code: 'JUR',
    fonction_nom: 'Juriste',
    date_effet: '2008-01-02',
  },
  classement_actuel: {
    id: 3,
    echelon: 5,
    echelon_numero: 2,
    grade: 6,
    grade_code: 'A1',
    grade_nom: 'Attaché',
    categorie_code: 'A',
    date_effet: '2008-01-02',
  },
  coordonnees: {
    id: 1,
    adresse: '12, avenue Kasa-Vubu',
    commune: 'Gombe',
    ville: 'Kinshasa',
    telephone: '+243810000000',
    telephone_secondaire: '',
    courriel: 'p.mukendi@example.cd',
    urgence_nom: 'Marie Mukendi',
    urgence_lien: 'Épouse',
    urgence_telephone: '+243820000000',
  },
  date_engagement: '2008-01-02',
  age: 40,
  anciennete: {
    annees: 17,
    mois: 2,
    jours: 12,
    jours_non_comptes: 0,
    date_reference: '2008-01-02',
    prochaine_annuite: '2026-01-02',
    suspendue: false,
  },
  contrat_actuel: {
    id: 1,
    type_contrat: 1,
    type_code: 'CDI',
    type_nom: 'Contrat à durée indéterminée',
    date_debut: '2008-01-02',
    date_fin: null,
    fin_periode_essai: '2008-04-01',
  },
  interim_actuel: null,
  reprise_attendue: null,
  date_sortie: null,
  retraite_prevue: null,
  engagement: null,
  conjoints: [],
  enfants: [],
}

const EVENEMENTS: evenementsApi.EvenementEtat[] = [
  {
    cle: 'classement-9',
    modele: 'classement',
    id: 9,
    evenement: 'promotion',
    evenement_libelle: 'Promotion',
    date: '2015-01-01',
    libelle: '',
    complet: true,
    details: {
      id: 9,
      grade_code: 'A1',
      grade_nom: 'Attaché',
      echelon_numero: 1,
      categorie_code: 'A',
    },
    manquantes: [],
    pieces: [],
    autres: [],
    autres_confidentielles: 0,
    operation: null,
  },
  {
    cle: 'contrat-1',
    modele: 'contrat',
    id: 1,
    evenement: 'engagement',
    evenement_libelle: 'Engagement',
    date: '2008-01-02',
    libelle: '',
    complet: false,
    details: {
      id: 1,
      type_code: 'CDI',
      type_nom: 'Contrat à durée indéterminée',
      date_debut: '2008-01-02',
      date_fin: null,
      fin_periode_essai: null,
    },
    manquantes: ['CTR', 'CNI'],
    pieces: [],
    autres: [],
    autres_confidentielles: 0,
    operation: null,
  },
  {
    cle: 'affectation-2',
    modele: 'affectation',
    id: 2,
    evenement: null,
    evenement_libelle: 'Engagement (inclus)',
    date: '2008-01-02',
    libelle: '',
    complet: true,
    details: { id: 2, unite_code: 'SCAR', unite_nom: 'Service carrière', fonction_nom: 'Juriste' },
    manquantes: [],
    pieces: [],
    autres: [],
    autres_confidentielles: 0,
    operation: null,
  },
]

const UNITES = [
  { id: 1, code: 'DG', parent: null },
  { id: 2, code: 'DRH', parent: 1 },
  { id: 3, code: 'SCAR', parent: 2 },
] as referentiels.Unite[]

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'u',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Gestion de carrière'],
    permissions: ['accounts.access_agents', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function mountAt(url: string) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/agents', name: 'agents', component: { template: '<div />' } },
      { path: '/agents/pieces', name: 'agents-pieces', component: { template: '<div />' } },
      { path: '/agents/:id', name: 'agents-fiche', component: AgentSummaryView },
    ],
  })
  await router.push(url)
  await router.isReady()
  const wrapper = mount(AgentSummaryView, { global: { plugins: [PrimeVue, ToastService, router] } })
  await flushPromises()
  return { wrapper, router }
}

describe('AgentSummaryView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(api.fetchAgentDetail).mockResolvedValue(AGENT)
    vi.mocked(evenementsApi.listEvenements).mockResolvedValue(EVENEMENTS)
    vi.mocked(referentiels.fetchUnites).mockResolvedValue(UNITES)
    vi.mocked(classementsApi.listClassements).mockResolvedValue([])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the header with age, seniority and hiring date', async () => {
    const { wrapper } = await mountAt('/agents/7')
    expect(api.fetchAgentDetail).toHaveBeenCalledWith(7)
    expect(wrapper.find('[data-test="fiche-nom"]').text()).toBe('Mukendi Kasongo Patrick')
    expect(wrapper.find('[data-test="fiche-statut"]').text()).toBe('En activité')
    expect(wrapper.find('[data-test="fiche-age"]').text()).toBe('40 ans')
    expect(wrapper.find('[data-test="fiche-anciennete"]').text()).toBe('17 ans 2 mois')
    expect(wrapper.find('[data-test="fiche-engagement"]').text()).toBe('02/01/2008')
  })

  it('shows the Carrière card with the classification history (promotions D14)', async () => {
    const { wrapper } = await mountAt('/agents/7')
    expect(classementsApi.listClassements).toHaveBeenCalledWith(7)
    expect(wrapper.find('[data-test="fiche-carriere"]').exists()).toBe(true)
  })

  it('shows the current position with the unit path', async () => {
    const { wrapper } = await mountAt('/agents/7')
    expect(referentiels.fetchUnites).toHaveBeenCalledWith({ toutes: true })
    expect(wrapper.find('[data-test="fiche-chemin"]').text()).toBe('DG › DRH › SCAR')
    expect(wrapper.find('[data-test="fiche-grade"]').text()).toContain('A1 — Attaché')
    const contrat = wrapper.find('[data-test="fiche-contrat"]').text()
    expect(contrat).toContain('Contrat à durée indéterminée (CDI)')
    expect(contrat).toContain('depuis le 02/01/2008')
    expect(contrat).toContain("Fin de la période d'essai le 01/04/2008")
  })

  it('hides contact details from everyone but the Direction RH', async () => {
    const { coordonnees: _, ...sans } = AGENT
    vi.mocked(api.fetchAgentDetail).mockResolvedValue(sans)
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-identite"]').text()).toContain('14/03/1985 (40 ans)')
    expect(wrapper.find('[data-test="fiche-coordonnees"]').exists()).toBe(false)
  })

  it('shows contact details to the Direction RH, or says they are missing', async () => {
    signIn('agents.view_coordonnees')
    let { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-coordonnees"]').text()).toContain(
      'Marie Mukendi (Épouse) +243820000000',
    )
    wrapper.unmount()
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({ ...AGENT, coordonnees: null })
    ;({ wrapper } = await mountAt('/agents/7'))
    expect(wrapper.find('[data-test="fiche-coordonnees-vides"]').text()).toBe('Non renseignées.')
  })

  it('shows and requests the bank account for the pay profiles only', async () => {
    let { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-compte"]').exists()).toBe(false)
    expect(api.fetchComptesBancaires).not.toHaveBeenCalled()
    wrapper.unmount()
    signIn('accounts.access_paie')
    const compte = {
      id: 4,
      banque: 1,
      banque_code: 'RAW',
      banque_nom: 'Rawbank',
      numero: '05100-0001',
      date_effet: '2008-01-02',
      statut: 'validee' as const,
      statut_libelle: 'Validée',
    }
    const nouveau = {
      ...compte,
      id: 5,
      numero: '05100-0002',
      statut: 'soumise' as const,
      statut_libelle: 'Soumise',
    }
    vi.mocked(api.fetchComptesBancaires).mockResolvedValue({
      comptes: [compte, nouveau],
      compte_actuel: compte,
    })
    ;({ wrapper } = await mountAt('/agents/7'))
    expect(api.fetchComptesBancaires).toHaveBeenCalledWith(7)
    expect(wrapper.find('[data-test="fiche-compte"]').text()).toContain('05100-0001')
    expect(wrapper.get('[data-test="fiche-compte-attente"]').text()).toContain(
      '05100-0002, soumise',
    )
  })

  it('groups the timeline by event, newest first, with the pieces state', async () => {
    const { wrapper } = await mountAt('/agents/7')
    const etapes = wrapper.findAll('[data-test="fiche-etape"]')
    expect(etapes.map((e) => e.find('[data-test="fiche-etape-libelle"]').text())).toEqual([
      'Promotion',
      'Engagement',
    ])
    expect(etapes[0]!.find('[data-test="fiche-etape-pieces"]').text()).toBe('Complet')
    expect(etapes[1]!.find('[data-test="fiche-etape-pieces"]').text()).toBe('2 pièces manquantes')
    expect(etapes[1]!.findAll('[data-test="fiche-ligne"]').map((l) => l.text())).toEqual([
      'Contrat : Contrat à durée indéterminée (CDI) depuis le 02/01/2008',
      'Affectation : SCAR — Service carrière · Juriste',
    ])
  })

  it("links to the agent's pieces", async () => {
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-pieces"]').attributes('href')).toBe(
      '/agents/pieces?agent=7',
    )
  })

  it('prints with the browser, with a footer naming the user', async () => {
    const print = vi.fn<() => void>()
    vi.stubGlobal('print', print)
    const { wrapper } = await mountAt('/agents/7')
    await wrapper.find('[data-test="fiche-imprimer"]').trigger('click')
    expect(print).toHaveBeenCalledOnce()
    expect(wrapper.find('[data-test="fiche-pied"]').text()).toMatch(
      /^Fiche imprimée le \d{2}\/\d{2}\/\d{4} par u — SyRH, ARPTC$/,
    )
    vi.unstubAllGlobals()
  })

  it('says when the agent does not exist', async () => {
    vi.mocked(api.fetchAgentDetail).mockRejectedValue(new ApiError(404, 'Introuvable'))
    const { wrapper } = await mountAt('/agents/999')
    expect(wrapper.find('[data-test="fiche-introuvable"]').text()).toContain('Agent introuvable.')
    expect(wrapper.find('[data-test="fiche-introuvable"] a').attributes('href')).toBe('/agents')
  })

  it('shows other errors', async () => {
    vi.mocked(api.fetchAgentDetail).mockRejectedValue(new Error('Erreur réseau'))
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-error"]').text()).toContain('Erreur réseau')
  })

  describe('validation (validation workflow D21)', () => {
    const operation = (statut: validationsApi.StatutOperation, auteur = 1) => ({
      id: 30,
      type_operation: 'engagement',
      statut,
      statut_libelle: { brouillon: 'Brouillon', soumise: 'Soumise', rejetee: 'Rejetée' }[
        statut as 'brouillon'
      ],
      auteur,
      dernier_motif: statut === 'rejetee' ? 'Le contrat n’est pas signé.' : null,
    })
    const avec = (op: ReturnType<typeof operation>) =>
      EVENEMENTS.map((e) =>
        e.evenement === 'engagement' || e.evenement === null ? { ...e, operation: op } : e,
      )

    it('tags pending steps and offers Soumettre to their author only', async () => {
      vi.mocked(evenementsApi.listEvenements).mockResolvedValue(avec(operation('brouillon')))
      const { wrapper } = await mountAt('/agents/7')
      const tags = wrapper.findAll('[data-test="fiche-etape-validation"]').map((t) => t.text())
      expect(tags).toEqual(['Brouillon'])
      expect(wrapper.findAll('[data-test="fiche-etape-soumettre"]')).toHaveLength(1)

      vi.mocked(evenementsApi.listEvenements).mockResolvedValue(avec(operation('brouillon', 2)))
      const other = await mountAt('/agents/7')
      expect(other.wrapper.find('[data-test="fiche-etape-soumettre"]').exists()).toBe(false)

      vi.mocked(evenementsApi.listEvenements).mockResolvedValue(avec(operation('soumise')))
      const sent = await mountAt('/agents/7')
      expect(sent.wrapper.find('[data-test="fiche-etape-soumettre"]').exists()).toBe(false)
    })

    it('shows the rejection reason and submits again', async () => {
      vi.mocked(evenementsApi.listEvenements).mockResolvedValue(avec(operation('rejetee')))
      vi.mocked(validationsApi.soumettre).mockResolvedValue({} as validationsApi.Operation)
      vi.mocked(validationsApi.fetchCompteur).mockResolvedValue({ a_valider: 0 })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.get('[data-test="fiche-etape-motif"]').text()).toContain(
        'Le contrat n’est pas signé.',
      )
      await wrapper.get('[data-test="fiche-etape-soumettre"]').trigger('click')
      await flushPromises()
      expect(validationsApi.soumettre).toHaveBeenCalledWith(30)
      expect(api.fetchAgentDetail).toHaveBeenCalledTimes(2)
    })

    it('says when the hiring is not validated yet', async () => {
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        engagement: operation('brouillon'),
      })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.get('[data-test="fiche-engagement-validation"]').text()).toContain('brouillon')
      vi.mocked(api.fetchAgentDetail).mockResolvedValue(AGENT)
      const validated = await mountAt('/agents/7')
      expect(validated.wrapper.find('[data-test="fiche-engagement-validation"]').exists()).toBe(
        false,
      )
    })
  })

  describe('dependants (wife D11)', () => {
    const CONJOINT: api.Conjoint = {
      id: 4,
      nom: 'Mbuyi',
      postnom: 'Kanku',
      prenom: 'Ruth',
      date_naissance: '1985-05-02',
      lieu_naissance: 'Kananga',
      date_mariage: '2010-08-14',
      operation: {
        id: 9,
        type_operation: 'mariage',
        statut: 'brouillon',
        statut_libelle: 'Brouillon',
        auteur: 1,
        dernier_motif: null,
      },
      fin: null,
    }
    const EDITOR = ['agents.add_conjoint', 'agents.change_conjoint']

    it('says when no dependant is recorded, and offers to add the wife to its editors', async () => {
      const reader = await mountAt('/agents/7')
      expect(reader.wrapper.get('[data-test="fiche-dependants-vide"]').text()).toBe(
        'Aucun dépendant enregistré.',
      )
      expect(reader.wrapper.find('[data-test="fiche-conjoint-ajouter"]').exists()).toBe(false)
      signIn(...EDITOR)
      const editor = await mountAt('/agents/7')
      expect(editor.wrapper.find('[data-test="fiche-conjoint-ajouter"]').exists()).toBe(true)
    })

    it('never offers a wife for a female agent', async () => {
      signIn(...EDITOR)
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({ ...AGENT, sexe: 'F' })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.find('[data-test="fiche-conjoint-ajouter"]').exists()).toBe(false)
    })

    it('shows the wife with her status, and Corriger while she is a draft', async () => {
      signIn(...EDITOR)
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({ ...AGENT, conjoints: [CONJOINT] })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.get('[data-test="fiche-conjoint"]').text()).toContain('Mbuyi Kanku Ruth')
      expect(wrapper.get('[data-test="fiche-conjoint-statut"]').text()).toBe('Brouillon')
      expect(wrapper.find('[data-test="fiche-conjoint-ajouter"]').exists()).toBe(false)
      expect(wrapper.find('[data-test="fiche-conjoint-corriger"]').exists()).toBe(true)

      const soumise = {
        ...CONJOINT.operation!,
        statut: 'soumise' as const,
        statut_libelle: 'Soumise',
      }
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        conjoints: [{ ...CONJOINT, operation: soumise }],
      })
      const sent = await mountAt('/agents/7')
      expect(sent.wrapper.find('[data-test="fiche-conjoint-corriger"]').exists()).toBe(false)
    })
  })

  describe('dependants (children D13)', () => {
    const operation = (statut: 'brouillon' | 'soumise' | 'validee', statut_libelle: string) => ({
      id: 10,
      type_operation: 'naissance',
      statut,
      statut_libelle,
      auteur: 1,
      dernier_motif: null,
    })
    const ENFANT: api.Enfant = {
      id: 5,
      nom: 'Mbuyi',
      postnom: '',
      prenom: 'Grâce',
      sexe: 'F',
      date_naissance: '2016-02-03',
      lieu_naissance: 'Kinshasa',
      age: 9,
      date_limite: '2041-02-03',
      operation: operation('brouillon', 'Brouillon'),
      fin: null,
    }
    const AINE: api.Enfant = {
      ...ENFANT,
      id: 6,
      prenom: 'Paul',
      sexe: 'M',
      date_naissance: '2012-01-01',
      age: 13,
      operation: operation('validee', 'Validée'),
    }
    const EDITOR = ['agents.add_enfant', 'agents.change_enfant']

    it('lists the children with their age and status, under the wife', async () => {
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({ ...AGENT, enfants: [AINE, ENFANT] })
      const { wrapper } = await mountAt('/agents/7')
      const rows = wrapper.findAll('[data-test="fiche-enfant"]')
      expect(rows.map((r) => r.text().split(' ')[0])).toEqual(['Mbuyi', 'Mbuyi'])
      expect(rows[0]!.text()).toContain('Né le 01/01/2012 à Kinshasa, 13 ans')
      expect(rows[1]!.text()).toContain('Née le 03/02/2016')
      expect(wrapper.get('[data-test="fiche-dependants-liste"]').text()).toContain('Fils')
      expect(wrapper.findAll('[data-test="fiche-enfant-statut"]').map((t) => t.text())).toEqual([
        'Brouillon',
      ])
      expect(wrapper.find('[data-test="fiche-dependants-vide"]').exists()).toBe(false)
    })

    it('offers Ajouter un enfant to its editors, for a female agent too', async () => {
      const reader = await mountAt('/agents/7')
      expect(reader.wrapper.find('[data-test="fiche-enfant-ajouter"]').exists()).toBe(false)
      signIn(...EDITOR)
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({ ...AGENT, sexe: 'F' })
      const editor = await mountAt('/agents/7')
      expect(editor.wrapper.find('[data-test="fiche-enfant-ajouter"]').exists()).toBe(true)
    })

    it('offers Corriger only on a draft or rejected child', async () => {
      signIn(...EDITOR)
      const soumis = { ...ENFANT, id: 7, operation: operation('soumise', 'Soumise') }
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        enfants: [AINE, ENFANT, soumis],
      })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.findAll('[data-test="fiche-enfant-corriger"]')).toHaveLength(1)
    })
  })

  describe('end of dependant status (D13)', () => {
    const op = (statut: 'brouillon' | 'soumise' | 'validee', statut_libelle: string) => ({
      id: 20,
      type_operation: 'fin_dependance',
      statut,
      statut_libelle,
      auteur: 1,
      dernier_motif: null,
    })
    const EPOUSE: api.Conjoint = {
      id: 4,
      nom: 'Mbuyi',
      postnom: '',
      prenom: 'Ruth',
      date_naissance: '1985-05-02',
      lieu_naissance: 'Kananga',
      date_mariage: '2010-08-14',
      operation: null,
      fin: null,
    }
    const ENFANT: api.Enfant = {
      id: 5,
      nom: 'Mbuyi',
      postnom: '',
      prenom: 'Grâce',
      sexe: 'F',
      date_naissance: '2016-02-03',
      lieu_naissance: 'Kinshasa',
      age: 9,
      date_limite: '2041-02-03',
      operation: null,
      fin: null,
    }
    const EDITOR = ['agents.add_findependance', 'agents.change_findependance']

    it('offers Fin de qualité on validated dependants without an end, to its editors', async () => {
      const brouillon = {
        ...ENFANT,
        id: 6,
        operation: { ...op('brouillon', 'Brouillon'), type_operation: 'naissance' },
      }
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        conjoints: [EPOUSE],
        enfants: [ENFANT, brouillon],
      })
      const reader = await mountAt('/agents/7')
      expect(reader.wrapper.find('[data-test="fiche-fin-ajouter"]').exists()).toBe(false)
      signIn(...EDITOR)
      const editor = await mountAt('/agents/7')
      expect(editor.wrapper.findAll('[data-test="fiche-fin-ajouter"]')).toHaveLength(2)
    })

    it('shows the end with its pending status, and Corriger on a draft end', async () => {
      signIn(...EDITOR)
      const fin = {
        id: 9,
        motif: 'divorce' as const,
        motif_libelle: 'Divorce',
        date_fin: '2020-06-01',
      }
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        conjoints: [{ ...EPOUSE, fin: { ...fin, operation: op('brouillon', 'Brouillon') } }],
      })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.get('[data-test="fiche-fin"]').text()).toContain('Fin : divorce le 01/06/2020')
      expect(wrapper.get('[data-test="fiche-fin-statut"]').text()).toBe('Brouillon')
      expect(wrapper.find('[data-test="fiche-fin-corriger"]').exists()).toBe(true)
      expect(wrapper.find('[data-test="fiche-fin-ajouter"]').exists()).toBe(false)
      expect(wrapper.get('dd[data-test="fiche-conjoint"]').classes()).not.toContain('termine')

      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        conjoints: [{ ...EPOUSE, fin: { ...fin, operation: null } }],
      })
      const ended = await mountAt('/agents/7')
      expect(ended.wrapper.get('dd[data-test="fiche-conjoint"]').classes()).toContain('termine')
      expect(ended.wrapper.find('[data-test="fiche-fin-statut"]').exists()).toBe(false)
    })

    it('offers a new wife once the earlier one has ended', async () => {
      signIn('agents.add_conjoint')
      const fin = {
        id: 9,
        motif: 'divorce' as const,
        motif_libelle: 'Divorce',
        date_fin: '2020-06-01',
      }
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        conjoints: [{ ...EPOUSE, fin: { ...fin, operation: op('soumise', 'Soumise') } }],
      })
      const pending = await mountAt('/agents/7')
      expect(pending.wrapper.find('[data-test="fiche-conjoint-ajouter"]').exists()).toBe(false)
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        conjoints: [{ ...EPOUSE, fin: { ...fin, operation: null } }],
      })
      const ended = await mountAt('/agents/7')
      expect(ended.wrapper.find('[data-test="fiche-conjoint-ajouter"]').exists()).toBe(true)
    })

    it('shows a child past the age limit as ended, without Fin de qualité', async () => {
      signIn(...EDITOR)
      vi.mocked(api.fetchAgentDetail).mockResolvedValue({
        ...AGENT,
        enfants: [{ ...ENFANT, date_naissance: '1999-01-01', age: 27, date_limite: '2024-01-01' }],
      })
      const { wrapper } = await mountAt('/agents/7')
      expect(wrapper.get('[data-test="fiche-enfant-limite"]').text()).toBe(
        '25 ans révolus le 01/01/2024',
      )
      expect(wrapper.get('dd[data-test="fiche-enfant"]').classes()).toContain('termine')
      expect(wrapper.find('[data-test="fiche-fin-ajouter"]').exists()).toBe(false)
    })
  })
})

describe('AgentSummaryView interim', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(evenementsApi.listEvenements).mockResolvedValue([])
    vi.mocked(referentiels.fetchUnites).mockResolvedValue(UNITES)
    vi.mocked(classementsApi.listClassements).mockResolvedValue([])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
  })
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the interim in force today next to the position (interims D15)', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({
      ...AGENT,
      interim_actuel: {
        id: 5,
        agent: 1,
        agent_matricule: 'ARPTC/0001/2008',
        agent_nom: 'Mukendi Patrick',
        unite: 2,
        unite_code: 'SCAR',
        unite_nom: 'Service Carrière',
        unite_type: 'service',
        fonction: 3,
        fonction_code: 'CS',
        fonction_nom: 'Chef de service',
        titulaire_remplace: 8,
        titulaire_matricule: 'ARPTC/0002/2008',
        titulaire_nom: 'Ilunga',
        date_debut: '2026-11-20',
        date_fin: '2026-12-20',
        reference_decision: 'DEC/INT/1',
        date_decision: '2026-11-15',
      },
    })
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-interim"]').text()).toContain('Chef de service, SCAR')
    expect(wrapper.find('[data-test="fiche-interim"]').text()).toContain("jusqu'au 20/12/2026")
  })
})

describe('AgentSummaryView suspension', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(evenementsApi.listEvenements).mockResolvedValue([])
    vi.mocked(referentiels.fetchUnites).mockResolvedValue(UNITES)
    vi.mocked(classementsApi.listClassements).mockResolvedValue([])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
  })
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the status and an awaited reprise in the header (suspensions D9, D14)', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({
      ...AGENT,
      statut: 'detache',
      statut_libelle: 'Détaché',
      reprise_attendue: '2026-11-01',
    })
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-statut"]').text()).toBe('Détaché')
    expect(wrapper.find('[data-test="fiche-reprise-attendue"]').text()).toBe(
      'Reprise attendue depuis le 01/11/2026',
    )
  })
})

describe('AgentSummaryView seniority', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(evenementsApi.listEvenements).mockResolvedValue([])
    vi.mocked(referentiels.fetchUnites).mockResolvedValue(UNITES)
    vi.mocked(classementsApi.listClassements).mockResolvedValue([])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
  })
  afterEach(() => {
    document.body.innerHTML = ''
  })

  const lignes = (wrapper: ReturnType<typeof mount>) =>
    wrapper.findAll('[data-test="fiche-anciennete-detail"]').map((d) => d.text())

  it('shows the next annuité when nothing is taken out (seniority D9)', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue(AGENT)
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-anciennete"]').text()).toBe('17 ans 2 mois')
    expect(lignes(wrapper)).toEqual(['Prochaine annuité le 02/01/2026'])
  })

  it('shows the days not counted and a stopped annuité (seniority D5, D7)', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({
      ...AGENT,
      anciennete: {
        annees: 4,
        mois: 3,
        jours: 0,
        jours_non_comptes: 731,
        date_reference: '2022-09-01',
        prochaine_annuite: null,
        suspendue: true,
      },
    })
    const { wrapper } = await mountAt('/agents/7')
    expect(lignes(wrapper)).toEqual(['dont 731 jours non comptés', 'Annuité suspendue'])
  })
})

describe('AgentSummaryView exit', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(evenementsApi.listEvenements).mockResolvedValue([])
    vi.mocked(referentiels.fetchUnites).mockResolvedValue(UNITES)
    vi.mocked(classementsApi.listClassements).mockResolvedValue([])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
  })
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows Sorti and the last day in the header (exit D8)', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({
      ...AGENT,
      statut: 'sorti',
      statut_libelle: 'Sorti',
      date_sortie: '2026-11-30',
    })
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-statut"]').text()).toBe('Sorti')
    expect(wrapper.find('[data-test="fiche-date-sortie"]').text()).toBe('Sorti le 30/11/2026')
  })
})

describe('AgentSummaryView retirement forecast', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(evenementsApi.listEvenements).mockResolvedValue([])
    vi.mocked(referentiels.fetchUnites).mockResolvedValue(UNITES)
    vi.mocked(classementsApi.listClassements).mockResolvedValue([])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
  })
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the forecast date, reason and mark (retirement forecast D12)', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({
      ...AGENT,
      retraite_prevue: {
        date: '2027-02-27',
        motif: 'age',
        motif_nom: "Limite d'âge",
        date_age: '2027-02-27',
        date_carriere: '2038-12-31',
        marque: '3',
        carriere_suspendue: false,
        donnees_incompletes: false,
        date_sortie: null,
      },
    })
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.get('[data-test="fiche-retraite"]').text()).toBe("27/02/2027 (Limite d'âge)")
    expect(wrapper.get('[data-test="fiche-retraite-marque"]').text()).toBe('Dans 3 mois')
  })

  it('shows nothing without a forecast', async () => {
    vi.mocked(api.fetchAgentDetail).mockResolvedValue({ ...AGENT, retraite_prevue: null })
    const { wrapper } = await mountAt('/agents/7')
    expect(wrapper.find('[data-test="fiche-retraite"]').exists()).toBe(false)
  })
})
