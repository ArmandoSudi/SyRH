import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import * as affectationsApi from '@/features/agents/api/affectations'
import * as api from '@/features/agents/api/classements'
import * as interimsApi from '@/features/agents/api/interims'
import * as sanctionsApi from '@/features/agents/api/sanctions'
import * as sortieApi from '@/features/agents/api/sortie'
import * as suspensionsApi from '@/features/agents/api/suspensions'
import type { OperationEvenement } from '@/features/agents/api/evenements'
import { useAuthStore } from '@/features/auth/stores/auth'
import type { StatutOperation } from '@/features/validations/api/validations'

import CarriereCard from '../CarriereCard.vue'

vi.mock('@/features/agents/api/classements', async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  listClassements: vi.fn<typeof api.listClassements>(),
}))
vi.mock('@/features/agents/api/affectations')
vi.mock('@/features/agents/api/interims')
vi.mock('@/features/agents/api/sanctions')
vi.mock('@/features/agents/api/suspensions')
vi.mock('@/features/agents/api/sortie')
vi.mock('@/features/referentiels/api/referentiels')

function operation(statut: StatutOperation, motif: string | null = null): OperationEvenement {
  return {
    id: 9,
    type_operation: 'promotion',
    statut,
    statut_libelle: statut,
    auteur: 1,
    dernier_motif: motif,
  }
}

const EMBAUCHE: api.ClassementHistorique = {
  id: 1,
  echelon: 200,
  echelon_numero: 1,
  grade: 20,
  grade_code: 'A2',
  grade_nom: 'Attaché',
  categorie_code: 'A',
  date_effet: '2018-01-01',
  reference_decision: '',
  date_decision: null,
  precedent: null,
  genre: null,
  operation: null,
}
const PROMOTION: api.ClassementHistorique = {
  id: 2,
  echelon: 210,
  echelon_numero: 1,
  grade: 21,
  grade_code: 'A1',
  grade_nom: 'Attaché principal',
  categorie_code: 'A',
  date_effet: '2023-01-01',
  reference_decision: 'DEC/2023/1',
  date_decision: '2023-01-10',
  precedent: {
    id: 1,
    echelon: 200,
    grade: 20,
    grade_code: 'A2',
    grade_nom: 'Attaché',
    echelon_numero: 1,
    date_effet: '2018-01-01',
  },
  genre: 'promotion',
  operation: operation('validee'),
}

const POSTE_INITIAL: affectationsApi.AffectationHistorique = {
  id: 11,
  unite: 3,
  unite_code: 'BAUT',
  unite_nom: 'Bureau Autorisations',
  unite_type: 'bureau',
  fonction: 4,
  fonction_code: 'ATB',
  fonction_nom: 'Attaché de bureau',
  date_effet: '2018-01-01',
  reference_decision: '',
  date_decision: null,
  precedent: null,
  genre: null,
  genre_libelle: null,
  operation: null,
}
const MUTATION: affectationsApi.AffectationHistorique = {
  ...POSTE_INITIAL,
  id: 12,
  unite: 2,
  unite_code: 'BCAR',
  unite_nom: 'Bureau Carrière',
  date_effet: '2026-03-01',
  reference_decision: 'DEC/2026/4',
  date_decision: '2026-02-10',
  precedent: {
    id: 11,
    unite: 3,
    unite_code: 'BAUT',
    unite_nom: 'Bureau Autorisations',
    fonction: 4,
    fonction_nom: 'Attaché de bureau',
    date_effet: '2018-01-01',
  },
  genre: 'mutation',
  genre_libelle: 'Mutation',
  operation: operation('soumise'),
}

const INTERIM: interimsApi.InterimLigne = {
  id: 21,
  agent: 7,
  agent_matricule: 'ARPTC/0005/2018',
  agent_nom: 'Kabeya Jean',
  unite: 2,
  unite_code: 'BCAR',
  unite_nom: 'Bureau Carrière',
  unite_type: 'bureau',
  fonction: 5,
  fonction_code: 'CB',
  fonction_nom: 'Chef de bureau',
  titulaire_remplace: 8,
  titulaire_matricule: 'ARPTC/0013/2019',
  titulaire_nom: 'Ilunga',
  date_debut: '2026-11-20',
  date_fin: '2026-12-20',
  reference_decision: 'DEC/INT/1',
  date_decision: '2026-11-15',
  role: 'assure',
  en_cours: true,
  operation: { ...operation('validee'), type_operation: 'interim' },
}

function periode(
  id: number,
  debut: string,
  fin: string,
  extra: Partial<suspensionsApi.PeriodeSuspension> = {},
): suspensionsApi.PeriodeSuspension {
  return {
    id,
    type_suspension: 1,
    type_code: 'DISPO',
    type_nom: 'Mise en disponibilité',
    evenement: 'disponibilite',
    duree_max_mois: 24,
    renouvellements_max: 1,
    date_debut: debut,
    date_fin: fin,
    renouvelle: null,
    reference_decision: 'DEC/S/1',
    date_decision: '2023-12-15',
    operation: { ...operation('validee'), type_operation: 'disponibilite' },
    ...extra,
  }
}

function chaine(
  periodes: suspensionsApi.PeriodeSuspension[],
  extra: Partial<suspensionsApi.ChaineSuspension> = {},
): suspensionsApi.ChaineSuspension {
  return {
    id: periodes[0]!.id,
    evenement: 'disponibilite',
    type_nom: 'Mise en disponibilité',
    periodes,
    reprise: null,
    en_cours: true,
    reprise_attendue: null,
    ...extra,
  }
}

const BLAME: sanctionsApi.Sanction = {
  id: 41,
  type: 2,
  type_code: 'BLA',
  type_nom: 'Blâme',
  retenue: false,
  datee: false,
  date_effet: '2025-03-10',
  motif: 'Retards répétés',
  taux_retenue: null,
  mois_retenue: null,
  fin_retenue: null,
  date_fin: null,
  reference_decision: 'DEC/SAN/1',
  date_decision: '2025-03-01',
  operation: { ...operation('validee'), type_operation: 'sanction' },
}
const RETENUE: sanctionsApi.Sanction = {
  ...BLAME,
  id: 42,
  type: 3,
  type_code: 'RET',
  type_nom: 'Retenue sur traitement',
  retenue: true,
  date_effet: '2026-11-02',
  taux_retenue: 20,
  mois_retenue: 3,
  fin_retenue: '2027-02-02',
  operation: { ...operation('a_approuver'), type_operation: 'sanction' },
}
const FELICITATIONS: sanctionsApi.Distinction = {
  id: 51,
  type: 1,
  type_code: 'FEL',
  type_nom: 'Lettre de félicitations',
  avec_montant: false,
  date_effet: '2025-06-30',
  motif: 'Projet mené à terme',
  montant: null,
  reference_decision: 'DEC/DIS/1',
  date_decision: '2025-06-20',
  operation: { ...operation('brouillon'), type_operation: 'distinction' },
}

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

async function mountCard() {
  const wrapper = mount(CarriereCard, {
    props: { agentId: 7 },
    global: { plugins: [PrimeVue, ToastService] },
  })
  await flushPromises()
  return wrapper
}

describe('CarriereCard', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(api.listClassements).mockResolvedValue([PROMOTION, EMBAUCHE])
    vi.mocked(affectationsApi.listAffectations).mockResolvedValue([MUTATION, POSTE_INITIAL])
    vi.mocked(interimsApi.listInterims).mockResolvedValue([])
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([])
    vi.mocked(sortieApi.getSortie).mockResolvedValue(null)
    vi.mocked(sanctionsApi.listSanctions).mockResolvedValue([RETENUE, BLAME])
    vi.mocked(sanctionsApi.listDistinctions).mockResolvedValue([FELICITATIONS])
  })
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('lists the history newest first with old → new and the decision', async () => {
    const wrapper = await mountCard()
    expect(api.listClassements).toHaveBeenCalledWith(7)
    const lignes = wrapper.findAll('[data-test="carriere-ligne"]')
    expect(lignes).toHaveLength(2)
    expect(lignes[0]!.text()).toContain('Promotion')
    expect(lignes[0]!.find('[data-test="carriere-classement"]').text()).toContain('A2 éch. 1')
    expect(lignes[0]!.find('[data-test="carriere-classement"]').text()).toContain('A1 éch. 1')
    expect(lignes[0]!.find('[data-test="carriere-decision"]').text()).toBe(
      'Décision DEC/2023/1 du 10/01/2023',
    )
    expect(lignes[1]!.text()).toContain('Engagement')
  })

  it('shows the button and the correction by permission only', async () => {
    vi.mocked(api.listClassements).mockResolvedValue([
      { ...PROMOTION, operation: operation('rejetee', 'Mauvaise date.') },
      EMBAUCHE,
    ])
    let wrapper = await mountCard()
    expect(wrapper.find('[data-test="carriere-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="carriere-corriger"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('Rejeté : « Mauvaise date. »')

    signIn('agents.add_classement', 'agents.change_classement')
    wrapper = await mountCard()
    expect(wrapper.find('[data-test="carriere-ajouter"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="carriere-corriger"]').exists()).toBe(true)
  })

  it('disables a new change while one is in progress (promotions D7)', async () => {
    signIn('agents.add_classement')
    vi.mocked(api.listClassements).mockResolvedValue([
      { ...PROMOTION, operation: operation('soumise') },
      EMBAUCHE,
    ])
    const wrapper = await mountCard()
    expect(wrapper.find('[data-test="carriere-ajouter"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-test="carriere-en-cours"]').text()).toContain('A1 éch. 1')
    expect(wrapper.find('[data-test="carriere-statut"]').text()).toBe('soumise')
  })

  it('lists the posts with old → new, the decision and a change in progress (transfers D14)', async () => {
    signIn('agents.add_affectation')
    const wrapper = await mountCard()
    expect(affectationsApi.listAffectations).toHaveBeenCalledWith(7)
    const lignes = wrapper.findAll('[data-test="poste-ligne"]')
    expect(lignes).toHaveLength(2)
    expect(lignes[0]!.text()).toContain('Mutation')
    expect(lignes[0]!.find('[data-test="poste-detail"]').text()).toContain('BAUT')
    expect(lignes[0]!.find('[data-test="poste-detail"]').text()).toContain('BCAR')
    expect(lignes[0]!.find('[data-test="poste-decision"]').text()).toBe(
      'Décision DEC/2026/4 du 10/02/2026',
    )
    expect(wrapper.find('[data-test="poste-ajouter"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-test="poste-en-cours"]').text()).toContain('BCAR')
  })

  it('hides the post actions without the permission', async () => {
    const wrapper = await mountCard()
    expect(wrapper.find('[data-test="poste-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="poste-corriger"]').exists()).toBe(false)
  })

  it('lists interims held and replaced, tagged in force (interims D14)', async () => {
    vi.mocked(interimsApi.listInterims).mockResolvedValue([
      INTERIM,
      {
        ...INTERIM,
        id: 22,
        role: 'remplace',
        en_cours: false,
        agent_nom: 'Mbuyi Paul',
        agent_matricule: 'ARPTC/0020/2020',
      },
    ])
    const wrapper = await mountCard()
    expect(interimsApi.listInterims).toHaveBeenCalledWith(7)
    const lignes = wrapper.findAll('[data-test="interim-ligne"]')
    expect(lignes).toHaveLength(2)
    expect(lignes[0]!.text()).toContain('Intérim')
    expect(lignes[0]!.find('[data-test="interim-en-cours"]').exists()).toBe(true)
    expect(lignes[0]!.find('[data-test="interim-detail"]').text()).toContain(
      'en remplacement de Ilunga (ARPTC/0013/2019)',
    )
    expect(lignes[0]!.find('[data-test="interim-decision"]').text()).toBe(
      'Décision DEC/INT/1 du 15/11/2026',
    )
    expect(lignes[1]!.text()).toContain('Remplacé par Mbuyi Paul')
    expect(lignes[1]!.find('[data-test="interim-en-cours"]').exists()).toBe(false)
  })

  it('says when a post was vacant and shows actions by permission', async () => {
    const brouillon = { ...INTERIM, titulaire_nom: null, en_cours: false,
      operation: { ...operation('brouillon'), type_operation: 'interim' } } // prettier-ignore
    vi.mocked(interimsApi.listInterims).mockResolvedValue([
      brouillon,
      { ...brouillon, id: 23, role: 'remplace' },
    ])
    let wrapper = await mountCard()
    expect(wrapper.find('[data-test="interim-detail"]').text()).toContain('poste vacant')
    expect(wrapper.find('[data-test="interim-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="interim-corriger"]').exists()).toBe(false)

    signIn('agents.add_interim', 'agents.change_interim')
    wrapper = await mountCard()
    expect(wrapper.find('[data-test="interim-ajouter"]').exists()).toBe(true)
    // Only the agent's own interim is corrected here, not one where they are replaced.
    expect(wrapper.findAll('[data-test="interim-corriger"]')).toHaveLength(1)
  })

  it('says when there is no interim', async () => {
    const wrapper = await mountCard()
    expect(wrapper.find('[data-test="interims-vide"]').text()).toBe('Aucun intérim enregistré.')
  })

  it('lists suspensions with their renewal, state and reprise (suspensions D19)', async () => {
    const first = periode(31, '2024-01-01', '2025-12-31')
    const renewal = periode(32, '2026-01-01', '2026-06-30', { renouvelle: 31 })
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([
      chaine([first, renewal], { reprise_attendue: '2026-07-01' }),
      chaine([periode(20, '2018-01-01', '2018-06-30')], {
        en_cours: false,
        reprise: {
          id: 5,
          suspension: 20,
          type_nom: 'Mise en disponibilité',
          suspension_debut: '2018-01-01',
          date_reprise: '2018-07-01',
          reference_decision: 'DEC/R/1',
          date_decision: '2018-06-20',
          operation: null,
        },
      }),
    ])
    const wrapper = await mountCard()
    expect(suspensionsApi.listSuspensions).toHaveBeenCalledWith(7)
    const lignes = wrapper.findAll('[data-test="position-ligne"]')
    expect(lignes).toHaveLength(2)
    const periodes = lignes[0]!.findAll('[data-test="position-periode"]')
    expect(periodes.map((p) => p.text().split(' ')[0])).toEqual(['Période', 'Renouvellement'])
    expect(lignes[0]!.find('[data-test="position-en-cours"]').exists()).toBe(true)
    expect(lignes[0]!.find('[data-test="position-reprise-attendue"]').text()).toBe(
      'Reprise attendue depuis le 01/07/2026',
    )
    expect(lignes[1]!.find('[data-test="position-reprise"]').text()).toContain(
      'Reprise de service le 01/07/2018',
    )
  })

  it('offers renewal and reprise on the open chain, by permission (suspensions D19)', async () => {
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([
      chaine([periode(31, '2024-01-01', '2025-12-31')]),
    ])
    let wrapper = await mountCard()
    expect(wrapper.find('[data-test="position-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="position-renouveler"]').exists()).toBe(false)

    signIn('agents.add_suspension', 'agents.add_reprise')
    wrapper = await mountCard()
    expect(wrapper.find('[data-test="position-renouveler"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="position-reprendre"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="position-ajouter"]').attributes('disabled')).toBeDefined()
    expect(wrapper.find('[data-test="position-ouverte"]').text()).toContain('Mise en disponibilité')
  })

  it('waits for a pending period before renewing; a closed chain allows a new one', async () => {
    signIn('agents.add_suspension', 'agents.add_reprise', 'agents.change_suspension')
    const brouillon = periode(31, '2024-01-01', '2025-12-31', {
      operation: { ...operation('brouillon'), type_operation: 'disponibilite' },
    })
    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([chaine([brouillon])])
    let wrapper = await mountCard()
    expect(wrapper.find('[data-test="position-renouveler"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="position-corriger"]').exists()).toBe(true)

    vi.mocked(suspensionsApi.listSuspensions).mockResolvedValue([
      chaine([periode(20, '2018-01-01', '2018-06-30')], {
        en_cours: false,
        reprise: {
          id: 5,
          suspension: 20,
          type_nom: 'Mise en disponibilité',
          suspension_debut: '2018-01-01',
          date_reprise: '2018-07-01',
          reference_decision: '',
          date_decision: null,
          operation: null,
        },
      }),
    ])
    wrapper = await mountCard()
    expect(wrapper.find('[data-test="position-ajouter"]').attributes('disabled')).toBeUndefined()
    expect(wrapper.find('[data-test="position-reprendre"]').exists()).toBe(false)
  })

  const SORTIE: sortieApi.Sortie = {
    id: 40,
    motif: 4,
    motif_code: 'DCD',
    motif_nom: 'Décès',
    retraite: false,
    deces: true,
    date_sortie: '2026-11-15',
    reference_decision: 'ADC/2026/12',
    date_decision: '2026-11-20',
    operation: { ...operation('soumise'), type_operation: 'sortie' },
    ayants_droit: [
      { lien: 'Épouse', id: 1, nom: 'Mbuyi Tshiela Marie', date_naissance: '1976-03-12' },
      { lien: 'Fils', id: 2, nom: 'Mukendi Junior', date_naissance: '2010-05-01' },
    ],
  }

  it('offers to record the exit by permission (exit D15)', async () => {
    let wrapper = await mountCard()
    expect(wrapper.find('[data-test="sortie-vide"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="sortie-ajouter"]').exists()).toBe(false)
    signIn('agents.add_sortie')
    wrapper = await mountCard()
    expect(wrapper.find('[data-test="sortie-ajouter"]').exists()).toBe(true)
  })

  it('shows a death with its status and ayants droit (exit D12, D15)', async () => {
    signIn('agents.add_sortie', 'agents.change_sortie')
    vi.mocked(sortieApi.getSortie).mockResolvedValue(SORTIE)
    const wrapper = await mountCard()
    const bloc = wrapper.find('[data-test="sortie-bloc"]')
    expect(bloc.text()).toContain('Décès')
    expect(bloc.text()).toContain('dernier jour de service le 15/11/2026')
    expect(wrapper.find('[data-test="sortie-statut"]').text()).toBe('soumise')
    expect(wrapper.find('[data-test="sortie-ayants-droit"]').text()).toContain(
      'Épouse : Mbuyi Tshiela Marie',
    )
    expect(wrapper.find('[data-test="sortie-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="sortie-corriger"]').exists()).toBe(false)
  })

  it('hides the new entries once the exit is validated (exit D7)', async () => {
    signIn('agents.add_affectation', 'agents.add_interim', 'agents.add_suspension')
    vi.mocked(sortieApi.getSortie).mockResolvedValue({
      ...SORTIE,
      operation: { ...operation('validee'), type_operation: 'sortie' },
    })
    const wrapper = await mountCard()
    for (const test of ['poste-ajouter', 'interim-ajouter', 'position-ajouter']) {
      expect(wrapper.find(`[data-test="${test}"]`).exists()).toBe(false)
    }
  })

  describe('sanctions and distinctions (sanctions and distinctions D14, D15)', () => {
    it('lists both newest first, with their effect, status and decision', async () => {
      signIn('agents.view_sanction')
      const wrapper = await mountCard()
      expect(sanctionsApi.listSanctions).toHaveBeenCalledWith(7)
      const lignes = wrapper.findAll('[data-test="decision-ligne"]')
      expect(lignes.map((l) => l.find('.genre').text())).toEqual([
        'Retenue sur traitement',
        'Lettre de félicitations',
        'Blâme',
      ])
      expect(lignes.map((l) => l.find('[data-test="decision-genre"]').text())).toEqual([
        'Sanction',
        'Distinction',
        'Sanction',
      ])
      expect(lignes[0]!.find('[data-test="decision-effet"]').text()).toBe(
        'retenue de 20 % pendant 3 mois',
      )
      expect(lignes[0]!.find('[data-test="decision-statut"]').text()).toBe('a_approuver')
      expect(lignes[2]!.text()).toContain('Décision DEC/SAN/1 du 01/03/2025')
      expect(lignes[2]!.find('[data-test="decision-statut"]').exists()).toBe(false)
    })

    it('asks no sanction without the permission and shows the distinctions only', async () => {
      const wrapper = await mountCard()
      expect(sanctionsApi.listSanctions).not.toHaveBeenCalled()
      const lignes = wrapper.findAll('[data-test="decision-ligne"]')
      expect(lignes.map((l) => l.find('.genre').text())).toEqual(['Lettre de félicitations'])

      vi.mocked(sanctionsApi.listDistinctions).mockResolvedValue([])
      const empty = await mountCard()
      expect(empty.get('[data-test="decisions-vide"]').text()).toBe(
        'Aucune distinction enregistrée.',
      )
    })

    it('offers each add button and the correction by permission and state', async () => {
      let wrapper = await mountCard()
      expect(wrapper.find('[data-test="sanction-ajouter"]').exists()).toBe(false)
      expect(wrapper.find('[data-test="distinction-ajouter"]').exists()).toBe(false)

      signIn(
        'agents.view_sanction',
        'agents.add_sanction',
        'agents.change_sanction',
        'agents.add_distinction',
        'agents.change_distinction',
      )
      wrapper = await mountCard()
      expect(wrapper.find('[data-test="sanction-ajouter"]').exists()).toBe(true)
      expect(wrapper.find('[data-test="distinction-ajouter"]').exists()).toBe(true)
      // Only the draft distinction is corrected: the sanctions are validated or pending.
      const corriger = wrapper.findAll('[data-test="decision-corriger"]')
      expect(corriger).toHaveLength(1)
    })

    it('hides the add buttons once the exit is validated', async () => {
      signIn('agents.view_sanction', 'agents.add_sanction', 'agents.add_distinction')
      vi.mocked(sortieApi.getSortie).mockResolvedValue({
        ...SORTIE,
        operation: { ...operation('validee'), type_operation: 'sortie' },
      })
      const wrapper = await mountCard()
      expect(wrapper.find('[data-test="sanction-ajouter"]').exists()).toBe(false)
      expect(wrapper.find('[data-test="distinction-ajouter"]').exists()).toBe(false)
    })
  })
})
