import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import * as api from '@/features/agents/api/classements'
import type { OperationEvenement } from '@/features/agents/api/evenements'
import { useAuthStore } from '@/features/auth/stores/auth'
import type { StatutOperation } from '@/features/validations/api/validations'

import CarriereCard from '../CarriereCard.vue'

vi.mock('@/features/agents/api/classements', async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  listClassements: vi.fn<typeof api.listClassements>(),
}))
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
})
