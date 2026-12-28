import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as catalogue from '@/features/formation/api/catalogue'
import * as api from '@/features/formation/api/plans'
import BesoinsTab from '@/features/formation/components/BesoinsTab.vue'
import PlanTab from '@/features/formation/components/PlanTab.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/formation/api/plans', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchSuivi: vi.fn<typeof api.fetchSuivi>(),
  creerPlan: vi.fn<typeof api.creerPlan>(),
  enregistrerLignes: vi.fn<typeof api.enregistrerLignes>(),
  ajouterBesoins: vi.fn<typeof api.ajouterBesoins>(),
  soumettrePlan: vi.fn<typeof api.soumettrePlan>(),
  fetchBesoins: vi.fn<typeof api.fetchBesoins>(),
  ecarterBesoin: vi.fn<typeof api.ecarterBesoin>(),
  reprendreBesoin: vi.fn<typeof api.reprendreBesoin>(),
}))
vi.mock('@/features/formation/api/catalogue', async (reel) => ({
  ...(await reel<typeof catalogue>()),
  fetchFormations: vi.fn<typeof catalogue.fetchFormations>(),
}))
vi.mock('@/features/referentiels/api/referentiels')

const PLAN: api.Plan = {
  id: 4,
  annee: 2026,
  numero: 1,
  statut: 'brouillon',
  statut_libelle: 'Brouillon',
  rejet: null,
  modifiable: true,
  budget: '500.00',
  lignes: [{ formation: 3, intitule: 'Excel avancé', agents: 5, cout: '500.00', trimestre: 1 }],
}
const LIGNE: api.LigneSuivi = {
  formation: 3,
  intitule: 'Excel avancé',
  au_plan: true,
  trimestre: 1,
  agents_prevus: 5,
  agents: 2,
  sessions: 2,
  sans_cout: 1,
  budget: '500.00',
  realise: '700.00',
  engage: '0.00',
  reste: '-200.00',
}
const VIDE: api.Suivi = {
  annee: 2026,
  en_vigueur: null,
  en_preparation: null,
  lignes: [],
  total: {},
}
const formation = (id: number, intitule: string, actif = true): catalogue.Formation => ({
  id,
  intitule,
  domaine: 'Informatique',
  objectifs: '',
  competences: '',
  duree_heures: null,
  actif,
})
const TOUTES = ['add', 'change'].flatMap((d) => [
  `formation.${d}_planformation`,
  `formation.${d}_besoin`,
])

function monter(composant: typeof PlanTab | typeof BesoinsTab, permissions = TOUTES) {
  const pinia = createPinia()
  setActivePinia(pinia)
  vi.spyOn(useAuthStore(), 'can').mockImplementation((p) => permissions.includes(p ?? ''))
  return mount(composant, {
    global: { plugins: [pinia, PrimeVue, ToastService] },
    attachTo: document.body,
  })
}

beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
  vi.mocked(catalogue.fetchFormations).mockResolvedValue([
    formation(3, 'Excel avancé'),
    formation(8, 'Anglais'),
    formation(9, 'Ancienne', false),
  ])
})
afterEach(() => {
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

describe('« Plan et budget »', () => {
  it('prepares the first plan of a year', async () => {
    vi.mocked(api.fetchSuivi).mockResolvedValue(VIDE)
    vi.mocked(api.creerPlan).mockResolvedValue({ ...VIDE, en_preparation: PLAN })
    const wrapper = monter(PlanTab)
    await flushPromises()
    expect(wrapper.get('[data-test=plan-aucun]').text()).toContain('Direction RH')
    await wrapper.get('[data-test=plan-preparer]').trigger('click')
    await flushPromises()
    expect(wrapper.findAll('[data-test=plan-ligne]')).toHaveLength(1)
    expect(wrapper.find('[data-test=plan-preparer]').exists()).toBe(false)
  })

  it('saves the lines, then submits, and keeps what was saved when refused', async () => {
    vi.mocked(api.fetchSuivi).mockResolvedValue({ ...VIDE, en_preparation: PLAN })
    const deux = { ...PLAN, lignes: [...PLAN.lignes, { ...PLAN.lignes[0]!, formation: 8 }] }
    vi.mocked(api.enregistrerLignes).mockResolvedValue({ ...VIDE, en_preparation: deux })
    vi.mocked(api.soumettrePlan).mockRejectedValue(
      new ApiError(400, 'Indiquez le coût prévu de : Anglais.'),
    )
    const wrapper = monter(PlanTab)
    await flushPromises()
    const ajout = wrapper
      .findAllComponents(Select)
      .find((s) => s.attributes('data-test') === 'plan-ajouter')!
    expect((ajout.props('options') as { id: number }[]).map((f) => f.id)).toEqual([8])
    ajout.vm.$emit('update:modelValue', 8)
    await flushPromises()
    const couts = wrapper
      .findAllComponents(InputNumber)
      .filter((c) => c.attributes('data-test') === 'plan-cout')
    couts[0]!.vm.$emit('update:modelValue', 650)
    await flushPromises()
    expect(wrapper.get('[data-test=plan-total]').text()).toContain('650,00')
    await wrapper.get('[data-test=plan-soumettre]').trigger('click')
    await flushPromises()
    expect(api.enregistrerLignes).toHaveBeenCalledWith(4, [
      { formation: 3, agents: 5, cout: '650.00', trimestre: 1 },
      { formation: 8, agents: 1, cout: null, trimestre: null },
    ])
    expect(wrapper.get('[data-test=plan-refus]').text()).toContain('Indiquez le coût')
    expect(wrapper.findAll('[data-test=plan-ligne]')).toHaveLength(2)
  })

  it('shows what is spent, and only reads for the others', async () => {
    vi.mocked(api.fetchSuivi).mockResolvedValue({
      ...VIDE,
      en_vigueur: { ...PLAN, statut: 'validee', modifiable: false },
      en_preparation: { ...PLAN, numero: 2, statut: 'soumise', modifiable: false },
      lignes: [LIGNE, { ...LIGNE, formation: 9, intitule: 'Zumba', au_plan: false }],
      total: LIGNE,
    })
    const wrapper = monter(PlanTab, [])
    await flushPromises()
    expect(wrapper.get('[data-test=plan-chiffres]').text()).toContain('-200,00 USD')
    const lignes = wrapper.get('[data-test=plan-suivi]').findAll('tbody tr')
    expect(lignes[0]!.text()).toContain('1 sans coût')
    expect(lignes[1]!.text()).toContain('Hors plan')
    expect(wrapper.get('[data-test=plan-preparation]').text()).toContain('5 agents')
    for (const nom of ['plan-preparer', 'plan-soumettre', 'plan-ajouter']) {
      expect(wrapper.find(`[data-test=${nom}]`).exists()).toBe(false)
    }
  })
})

describe('« Besoins »', () => {
  const BESOIN: api.Besoin = {
    id: 1,
    annee: 2026,
    unite: 2,
    unite_nom: 'Service Social',
    formation: 3,
    formation_intitule: 'Excel avancé',
    agents: 4,
    priorite: 'haute',
    priorite_libelle: 'Haute',
    motif: '',
    motif_ecart: '',
    etat: 'a_etudier',
  }

  it('sets a need aside with a reason, and takes one back', async () => {
    vi.mocked(api.fetchBesoins).mockResolvedValue([
      BESOIN,
      { ...BESOIN, id: 2, etat: 'ecarte', motif_ecart: 'Déjà suivie' },
      { ...BESOIN, id: 3, etat: 'au_plan' },
    ])
    vi.mocked(api.ecarterBesoin).mockResolvedValue(BESOIN)
    vi.mocked(api.reprendreBesoin).mockResolvedValue(BESOIN)
    const wrapper = monter(BesoinsTab)
    await flushPromises()
    expect(wrapper.findAll('[data-test=besoin-etat]').map((e) => e.text())).toEqual([
      'À étudier',
      'Écarté',
      'Au plan',
    ])
    expect(wrapper.findAll('[data-test=besoin-ecarter]')).toHaveLength(1)
    await wrapper.get('[data-test=besoin-ecarter]').trigger('click')
    await flushPromises()
    const texte = document.querySelector<HTMLTextAreaElement>('[data-test=motif-texte]')!
    texte.value = 'Trop tôt'
    texte.dispatchEvent(new Event('input'))
    document.querySelector<HTMLElement>('[data-test=motif-confirmer]')!.click()
    await flushPromises()
    expect(api.ecarterBesoin).toHaveBeenCalledWith(1, 'Trop tôt')
    await wrapper.get('[data-test=besoin-reprendre]').trigger('click')
    await flushPromises()
    expect(api.reprendreBesoin).toHaveBeenCalledWith(2)
  })
})
