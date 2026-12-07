import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/absencesPaie'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as referentiels from '@/features/referentiels/api/referentiels'
import * as validations from '@/features/validations/api/validations'

import AbsencesPaieView from '../AbsencesPaieView.vue'
import SaisieMoisView from '../SaisieMoisView.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/agents/api/absencesPaie', async (original) => ({
  ...(await original<typeof api>()),
  fetchAbsencesPaie: vi.fn<typeof api.fetchAbsencesPaie>(),
  soumettreReleve: vi.fn<typeof api.soumettreReleve>(),
  fetchGrilleMois: vi.fn<typeof api.fetchGrilleMois>(),
  saisirMois: vi.fn<typeof api.saisirMois>(),
}))
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/features/validations/api/validations')

const LIGNE: api.LignePaie = {
  agent: 7,
  matricule: 'AR/0007/20',
  agent_nom: 'Mukendi Aline',
  unite_nom: 'Bureau carrières',
  mois: '2025-03',
  jours: { non_remuneree: 5, retenue_salaire: 0, transport_retenu: 0 },
  calendaires: 7,
  absences: [
    { type_nom: 'Absence injustifiée', du: '2025-03-10', au: '2025-03-16',
      effet_paie_libelle: 'Non rémunérée' }, // prettier-ignore
  ],
}
const page = (extra: Partial<api.MoisPaie> = {}): api.MoisPaie => ({
  mois: '2025-03',
  debut: '2025-03-01',
  fin: '2025-03-31',
  base: 26,
  fige: false,
  releve: null,
  peut_soumettre: true,
  blocage: '',
  lignes: [LIGNE],
  corrections: [],
  en_attente: [],
  heures: [],
  corrections_heures: [],
  heures_en_attente: [],
  ...extra,
})
const RELEVE: api.Releve = {
  id: 1,
  operation: 9,
  statut: 'rejetee',
  statut_libelle: 'Rejetée',
  auteur: 'Kabongo Élodie',
  date_soumission: '2025-03-28T09:00:00Z',
  motif_rejet: 'Il manque une absence.',
}

async function monter(view: typeof AbsencesPaieView | typeof SaisieMoisView, url = '/') {
  const vide = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: vide },
      { path: '/agents/:id', name: 'agents-fiche', component: vide },
      { path: '/paie', name: 'agents-absences-paie', component: vide },
      { path: '/saisie', name: 'agents-saisie-mois', component: vide },
    ],
  })
  await router.push(url)
  const wrapper = mount(view, {
    global: { plugins: [PrimeVue, ToastService, router], stubs: { teleport: true } },
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
  vi.spyOn(useAuthStore(), 'can').mockReturnValue(true)
  vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  vi.mocked(validations.fetchCompteur).mockResolvedValue({ a_valider: 0 })
  vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(page())
})
afterEach(() => {
  vi.unstubAllGlobals()
})

describe('AbsencesPaieView', () => {
  it('shows the days per agent and effect, for the month of the link', async () => {
    const wrapper = await monter(AbsencesPaieView, '/?mois=2025-03')
    expect(api.fetchAbsencesPaie).toHaveBeenCalledWith('2025-03', null)
    expect(wrapper.get('[data-test="paie-mois"]').text()).toBe('mars 2025')
    expect(wrapper.get('[data-test="paie-non_remuneree"]').text()).toBe('5')
    expect(wrapper.find('[data-test="paie-retenue_salaire"]').exists()).toBe(false)
    expect(wrapper.get('[data-test="paie-liste"]').text()).toContain('du 10/03/2025 au 16/03/2025')
    expect(wrapper.get('[data-test="paie-agent"]').attributes('href')).toBe('/agents/7#absences')
  })

  it('shows corrections with their month and sign, and why a statement was rejected', async () => {
    const jours = { non_remuneree: -2, retenue_salaire: 3, transport_retenu: 0 }
    vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(
      page({ corrections: [{ ...LIGNE, mois: '2025-02', jours }], lignes: [], releve: RELEVE }),
    )
    const wrapper = await monter(AbsencesPaieView)
    const section = wrapper.get('[data-test="paie-corrections"]')
    expect(section.get('[data-test="paie-mois-corrige"]').text()).toBe('février 2025')
    expect(section.get('[data-test="paie-non_remuneree"]').text()).toBe('−2')
    expect(section.get('[data-test="paie-retenue_salaire"]').text()).toBe('+3')
    expect(wrapper.get('[data-test="paie-rejet"]').text()).toContain('Il manque une absence.')
  })

  it('shows the overtime per band, its corrections and the pending entries', async () => {
    const heures: api.LigneHeures = {
      agent: 7, matricule: 'AR/0007/20', agent_nom: 'Mukendi Aline', unite_nom: null,
      mois: '2025-03', tranches: { jour: 120, nuit: 75, repos: 0, ferie: 0 }, minutes: 195,
    } // prettier-ignore
    vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(
      page({
        heures: [heures],
        corrections_heures: [
          { ...heures, mois: '2025-02', tranches: { jour: 60, nuit: -60, repos: 0, ferie: 0 }, minutes: 0 }, // prettier-ignore
        ],
        heures_en_attente: [
          { id: 4, agent: 8, agent_nom: 'Ilunga Paul', date: '2025-03-20', minutes: 90,
            statut: 'soumise', statut_libelle: 'Soumise' }, // prettier-ignore
        ],
      }),
    )
    const wrapper = await monter(AbsencesPaieView)
    const mois = wrapper.get('[data-test="paie-heures"]')
    expect(mois.get('[data-test="paie-heures-nuit"]').text()).toBe('1\u00a0h\u00a015')
    expect(mois.text()).toContain('3\u00a0h\u00a015')
    const corrections = wrapper.get('[data-test="paie-corrections"]')
    expect(corrections.get('[data-test="paie-heures-jour"]').text()).toBe('+1\u00a0h')
    expect(corrections.get('[data-test="paie-heures-nuit"]').text()).toBe('−1\u00a0h')
    expect(wrapper.get('[data-test="paie-attente"]').text()).toContain(
      '1\u00a0h\u00a030 supplémentaires',
    )
  })

  it('submits after a warning about every service', async () => {
    const attente: api.AbsenceEnAttente = {
      id: 3, agent: 8, agent_nom: 'Ilunga Paul', type_nom: 'Maladie', date_debut: '2025-03-20',
      fin_effective: '2025-03-21', statut: 'soumise', statut_libelle: 'Soumise',
    } // prettier-ignore
    const wrapper = await monter(AbsencesPaieView)
    await wrapper.findComponent({ name: 'TreeSelect' }).vm.$emit('update:modelValue', { 4: true })
    await flushPromises()
    expect(api.fetchAbsencesPaie).toHaveBeenLastCalledWith('2025-03', 4)
    vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(page({ en_attente: [attente] }))
    await wrapper.get('[data-test="paie-soumettre"]').trigger('click')
    await flushPromises()
    expect(api.fetchAbsencesPaie).toHaveBeenLastCalledWith('2025-03', null)
    expect(wrapper.get('[data-test="releve-avertissement"]').text()).toContain('Ilunga Paul')
    vi.mocked(api.soumettreReleve).mockResolvedValue(page())
    await wrapper.get('[data-test="releve-confirmer"]').trigger('click')
    await flushPromises()
    expect(api.soumettreReleve).toHaveBeenCalledWith('2025-03')
  })

  it('hides the submission and says why when it is not possible', async () => {
    vi.mocked(api.fetchAbsencesPaie).mockResolvedValue(
      page({ peut_soumettre: false, blocage: 'Le prochain relevé est celui de mai.' }),
    )
    const wrapper = await monter(AbsencesPaieView)
    expect(wrapper.find('[data-test="paie-soumettre"]').exists()).toBe(false)
    expect(wrapper.get('[data-test="paie-etat"]').text()).toContain('celui de mai')
  })

  it('says when the page cannot be loaded', async () => {
    vi.mocked(api.fetchAbsencesPaie).mockRejectedValue(new ApiError(403, 'Accès refusé'))
    const wrapper = await monter(AbsencesPaieView)
    expect(wrapper.get('[data-test="paie-erreur"]').text()).toContain('Accès refusé')
  })
})

describe('SaisieMoisView', () => {
  const GRILLE: api.GrilleMois = {
    mois: '2025-03',
    jours_feries: [{ date: '2025-03-12', nom: 'Deuil' }],
    types: [{ id: 5, nom: 'Absence injustifiée', effet_paie_libelle: 'Non rémunérée',
              avec_validation: true }], // prettier-ignore
    releve_soumis: true,
    agents: [
      {
        id: 7,
        matricule: 'AR/0007/20',
        nom: 'Mukendi Aline',
        absences: [{ id: 1, type_nom: 'Maladie', date_debut: '2025-02-20',
                     fin_effective: '2025-03-04', statut: 'validee' }], // prettier-ignore
      },
    ],
  }

  async function monterGrille() {
    vi.mocked(api.fetchGrilleMois).mockResolvedValue(GRILLE)
    const wrapper = await monter(SaisieMoisView, '/?mois=2025-03')
    await wrapper.findComponent({ name: 'TreeSelect' }).vm.$emit('update:modelValue', { 4: true })
    await flushPromises()
    return wrapper
  }

  it('lets only free working days be clicked, and saves them per agent', async () => {
    const wrapper = await monterGrille()
    expect(api.fetchGrilleMois).toHaveBeenCalledWith('2025-03', 4)
    const jour = (d: string) => wrapper.find(`[data-test="case-7-2025-03-${d}"]`)
    // Recorded absence, Sunday, holiday; a Saturday can be clicked.
    expect(['04', '09', '12', '08'].map((d) => jour(d).exists())).toEqual([false, false, false, true]) // prettier-ignore
    expect(wrapper.find('[data-test="saisie-correction"]').exists()).toBe(true)
    for (const d of ['10', '08', '11', '11']) await jour(d).trigger('click')
    expect(wrapper.get('[data-test="saisie-compte"]').text()).toBe('2 jours pour 1 agent')
    const bouton = wrapper.get('[data-test="saisie-enregistrer"]')
    expect(bouton.attributes('disabled')).toBeDefined() // no type yet
    expect(wrapper.get('[data-test="saisie-suivant"]').attributes('disabled')).toBeDefined()
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 5)
    vi.mocked(api.saisirMois).mockResolvedValue({ absences: 1 })
    await bouton.trigger('click')
    await flushPromises()
    expect(api.saisirMois).toHaveBeenCalledWith('2025-03', 5, [
      { agent: 7, jours: ['2025-03-08', '2025-03-10'] },
    ])
    expect(wrapper.get('[data-test="saisie-compte"]').text()).toBe('Aucun jour choisi.')
  })

  it('keeps the clicked days and names the refused rows', async () => {
    const wrapper = await monterGrille()
    await wrapper.get('[data-test="case-7-2025-03-10"]').trigger('click')
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 5)
    const agents = [{ agent: 7, nom: 'Mukendi Aline', erreurs: ['Hors contrat.'] }]
    vi.mocked(api.saisirMois).mockRejectedValue(new ApiError(400, 'x', {}, { agents }))
    await wrapper.get('[data-test="saisie-enregistrer"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="saisie-refus"]').text()).toContain('Hors contrat.')
    expect(wrapper.get('[data-test="saisie-compte"]').text()).toBe('1 jour pour 1 agent')
  })
})
