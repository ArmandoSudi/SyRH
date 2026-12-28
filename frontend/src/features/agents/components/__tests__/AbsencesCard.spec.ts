import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/absences'
import type { AbsenceFiche } from '@/features/agents/api/absences'
import * as maladies from '@/features/agents/api/maladies'
import type { OperationEvenement } from '@/features/agents/api/evenements'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as validations from '@/features/validations/api/validations'
import type { StatutOperation } from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import AbsencesCard from '../AbsencesCard.vue'

vi.mock('@/features/agents/api/absences', async (original) => ({
  ...(await original<typeof api>()),
  listAbsences: vi.fn<typeof api.listAbsences>(),
  annulerAbsence: vi.fn<typeof api.annulerAbsence>(),
  enregistrerNaissance: vi.fn<typeof api.enregistrerNaissance>(),
  raccourcirAbsence: vi.fn<typeof api.raccourcirAbsence>(),
}))
vi.mock('@/features/validations/api/validations')
vi.mock('@/features/agents/api/maladies')
vi.mock('@/features/agents/api/documents')
vi.mock('@/features/referentiels/api/referentiels')

function operation(statut: StatutOperation, auteur = 1): OperationEvenement {
  return { id: 30, type_operation: 'absence', statut, statut_libelle: statut, auteur,
           dernier_motif: statut === 'rejetee' ? 'Dates à revoir' : null } // prettier-ignore
}

function absence(id: number, extra: Partial<AbsenceFiche> = {}): AbsenceFiche {
  return {
    id,
    type: 3,
    type_code: 'MAL',
    type_nom: 'Maladie',
    effet_paie: 'retenue_salaire',
    nature: 'maladie',
    avec_validation: true,
    piece_exigee: 'CMD',
    date_debut: '2025-03-10',
    date_fin: '2025-03-14',
    date_fin_reelle: null,
    fin_effective: '2025-03-14',
    duree: 5,
    motif: 'Grippe',
    statut: 'validee',
    statut_libelle: 'Validée',
    date_annulation: null,
    motif_annulation: '',
    annule_par_nom: null,
    operation: operation('validee', 2),
    complet: true,
    manquantes: [],
    pieces: [
      {
        code: 'CMD',
        nom: 'Certificat médical',
        obligatoire: true,
        satisfaite: true,
        documents: [],
        confidentielles: 1,
      },
    ],
    autres: [],
    autres_confidentielles: 0,
    ...extra,
  }
}

const VALIDEE = absence(1)
const BROUILLON = absence(2, {
  type_nom: 'Congé annuel',
  piece_exigee: '',
  pieces: [],
  statut: 'brouillon',
  statut_libelle: 'Brouillon',
  operation: operation('brouillon'),
  duree: 1,
  date_debut: '2025-04-01',
  date_fin: '2025-04-01',
  fin_effective: '2025-04-01',
})
const ANNULEE = absence(3, {
  statut: 'annulee',
  statut_libelle: 'Annulée',
  date_annulation: '2025-05-02T10:00:00Z',
  motif_annulation: 'Saisie en double',
  annule_par_nom: 'Agent Personnel',
  pieces: [
    {
      code: 'CMD',
      nom: 'Certificat médical',
      obligatoire: true,
      satisfaite: false,
      documents: [],
      confidentielles: 0,
    },
  ],
})

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    // The author of the drafts when they may write (operation(), auteur 1), else a reader.
    id: permissions.length ? 1 : 99,
    username: 'u',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Administration du personnel'],
    permissions: ['accounts.access_agents', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function mountCard() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' } }],
  })
  await router.push('/')
  const wrapper = mount(AbsencesCard, {
    props: { agentId: 7, feminin: true },
    global: { plugins: [PrimeVue, ToastService, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

describe('AbsencesCard', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    signIn()
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    vi.mocked(maladies.fetchCumulMaladie).mockResolvedValue({ cumul: 0, depuis: '2024-03-15' })
    vi.mocked(api.listAbsences).mockResolvedValue([BROUILLON, VALIDEE, ANNULEE])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('lists the absences with days, length, status and piece, read only for readers', async () => {
    const wrapper = await mountCard()
    expect(api.listAbsences).toHaveBeenCalledWith(7)
    const rows = wrapper.findAll('[data-test="absence"]')
    expect(rows).toHaveLength(3)
    expect(rows[0]!.text()).toContain('Congé annuel')
    expect(rows[0]!.find('[data-test="absence-duree"]').text()).toBe('1 jour')
    expect(rows[1]!.text()).toContain('du 10/03/2025 au 14/03/2025')
    expect(rows[1]!.find('[data-test="absence-statut"]').text()).toBe('Validée')
    expect(rows[1]!.find('[data-test="absence-confidentielle"]').text()).toContain(
      'Pièce confidentielle',
    )
    expect(rows[2]!.find('[data-test="absence-annulation"]').text()).toContain('Saisie en double')
    expect(rows[2]!.find('[data-test="absence-manquante"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="absence-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="absence-soumettre"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="absence-annuler"]').exists()).toBe(false)
  })

  it('offers add, correct and submit on a draft, cancel and shorten on a validated one', async () => {
    signIn('agents.add_absence', 'agents.change_absence')
    const wrapper = await mountCard()
    const [brouillon, validee, annulee] = wrapper.findAll('[data-test="absence"]')
    expect(wrapper.find('[data-test="absence-ajouter"]').exists()).toBe(true)
    expect(brouillon!.find('[data-test="absence-soumettre"]').exists()).toBe(true)
    expect(brouillon!.find('[data-test="absence-corriger"]').exists()).toBe(true)
    expect(brouillon!.find('[data-test="absence-annuler"]').exists()).toBe(false)
    expect(validee!.find('[data-test="absence-corriger"]').exists()).toBe(false)
    expect(validee!.find('[data-test="absence-annuler"]').exists()).toBe(true)
    expect(validee!.find('[data-test="absence-raccourcir"]').exists()).toBe(true)
    expect(annulee!.find('[data-test="absence-annuler"]').exists()).toBe(false)
  })

  it('shows the sick leave cumul and records the birth date of a maternity leave', async () => {
    signIn('agents.change_absence')
    vi.mocked(maladies.fetchCumulMaladie).mockResolvedValue({ cumul: 42, depuis: '2024-03-15' })
    const maternite = absence(5, {
      nature: 'maternite',
      type_nom: 'Maternité',
      naissance_prevue: '2025-04-01',
      naissance: null,
    })
    vi.mocked(api.listAbsences).mockResolvedValue([maternite, VALIDEE])
    vi.mocked(api.enregistrerNaissance).mockResolvedValue(maternite)
    const wrapper = await mountCard()
    expect(wrapper.find('[data-test="absences-cumul"]').text()).toContain('42 jours')
    expect(wrapper.find('[data-test="absence-naissance"]').text()).toBe(
      'Naissance prévue le 01/04/2025.',
    )
    expect(wrapper.findAll('[data-test="absence-saisir-naissance"]')).toHaveLength(1)
    await wrapper.find('[data-test="absence-saisir-naissance"]').trigger('click')
    await flushPromises()
    await wrapper
      .findComponent({ name: 'DatePicker' })
      .vm.$emit('update:modelValue', new Date(2025, 3, 2))
    await wrapper.find('[data-test="absence-suite-confirmer"]').trigger('click')
    await flushPromises()
    expect(api.enregistrerNaissance).toHaveBeenCalledWith(7, 5, '2025-04-02')
    expect(wrapper.emitted('change')).toHaveLength(1)
  })

  it('submits a draft and reloads', async () => {
    signIn('agents.add_absence', 'agents.change_absence')
    vi.mocked(validations.soumettre).mockResolvedValue({} as never)
    const wrapper = await mountCard()
    await wrapper.find('[data-test="absence-soumettre"] button, [data-test="absence-soumettre"]')
      .trigger('click') // prettier-ignore
    await flushPromises()
    expect(validations.soumettre).toHaveBeenCalledWith(30)
    expect(api.listAbsences).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('change')).toHaveLength(1)
  })

  it('cancels with a reason and shows the error on its field', async () => {
    signIn('agents.change_absence')
    vi.mocked(api.annulerAbsence)
      .mockRejectedValueOnce(
        new ApiError(400, 'Requête invalide', {
          motif_annulation: ["Indiquez le motif de l'annulation."],
        }),
      )
      .mockResolvedValueOnce({ ...VALIDEE, statut: 'annulee' })
    const wrapper = await mountCard()
    await wrapper.find('[data-test="absence-annuler"]').trigger('click')
    await flushPromises()
    const confirmer = document.querySelector(
      '[data-test="absence-suite-confirmer"]',
    ) as HTMLButtonElement
    confirmer.click()
    await flushPromises()
    expect(document.body.textContent).toContain("Indiquez le motif de l'annulation.")
    const motif = document.querySelector(
      '[data-test="absence-motif-annulation"]',
    ) as HTMLTextAreaElement
    motif.value = 'Saisie en double'
    motif.dispatchEvent(new Event('input'))
    confirmer.click()
    await flushPromises()
    expect(api.annulerAbsence).toHaveBeenLastCalledWith(7, 1, 'Saisie en double')
    expect(wrapper.emitted('change')).toHaveLength(1)
  })
})
