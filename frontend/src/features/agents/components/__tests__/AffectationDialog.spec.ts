import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/affectations'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import AffectationDialog from '../AffectationDialog.vue'

vi.mock('@/features/agents/api/affectations')
vi.mock('@/features/referentiels/api/referentiels')

const PRECEDENTE: api.AffectationPrecedente = {
  id: 1,
  unite: 3,
  unite_code: 'BAUT',
  unite_nom: 'Bureau Autorisations',
  fonction: 4,
  fonction_nom: 'Attaché de bureau',
  date_effet: '2018-01-01',
}

async function open() {
  const wrapper = mount(AffectationDialog, {
    props: { agentId: 7, affectation: null, precedent: PRECEDENTE, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('AffectationDialog', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.mocked(referentiels.fetchUnites).mockResolvedValue([
      {
        id: 2,
        code: 'BCAR',
        nom: 'Bureau Carrière',
        parent: null,
        date_ouverture: '2015-01-01',
        date_fermeture: null,
      },
      {
        id: 3,
        code: 'BAUT',
        nom: 'Bureau Autorisations',
        parent: null,
        date_ouverture: '2015-01-01',
        date_fermeture: null,
      },
      {
        id: 9,
        code: 'BOLD',
        nom: 'Ancien bureau',
        parent: null,
        date_ouverture: '2015-01-01',
        date_fermeture: '2020-01-01',
      },
    ] as referentiels.Unite[])
    vi.mocked(referentiels.fetchFonctions).mockResolvedValue([
      {
        id: 4,
        code: 'ATB',
        nom: 'Attaché de bureau',
        date_ouverture: '2015-01-01',
        date_fermeture: null,
      },
      {
        id: 5,
        code: 'CB',
        nom: 'Chef de bureau',
        date_ouverture: '2015-01-01',
        date_fermeture: null,
      },
    ] as referentiels.Fonction[])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows the previous post and offers only open units', async () => {
    const wrapper = await open()
    expect(document.body.textContent).toContain('Nouvelle affectation')
    expect(el('affectation-precedente').textContent).toContain('BAUT · Attaché de bureau')
    const tree = wrapper.findComponent({ name: 'TreeSelect' })
    const labels = (tree.props('options') as { label: string }[]).map((n) => n.label)
    expect(labels).toEqual(['BAUT — Bureau Autorisations', 'BCAR — Bureau Carrière'])
  })

  it('sends the entry and shows the holder refusal under the function', async () => {
    vi.mocked(api.ajouterAffectation).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        fonction: ['Ce poste est déjà occupé par Ilunga (ARPTC/0013/2019) le 01/03/2026.'],
      }),
    )
    await open()
    el('affectation-enregistrer').click()
    await flushPromises()
    expect(api.ajouterAffectation).toHaveBeenCalledWith(7, {
      unite: 3,
      fonction: 4,
      date_effet: null,
      reference_decision: '',
      date_decision: null,
    })
    expect(document.body.textContent).toContain('Ce poste est déjà occupé par Ilunga')
  })

  it('shows a general refusal next to field errors', async () => {
    const body = {
      non_field_errors: ["L'agent est déjà dans cette unité avec cette fonction."],
      reference_decision: ['La référence de la décision est obligatoire pour une mutation.'],
    }
    vi.mocked(api.ajouterAffectation).mockRejectedValue(
      new ApiError(
        400,
        body.non_field_errors[0]!,
        { reference_decision: body.reference_decision },
        body,
      ),
    )
    await open()
    el('affectation-enregistrer').click()
    await flushPromises()
    expect(el('affectation-erreur').textContent).toContain('déjà dans cette unité')
    expect(document.body.textContent).toContain('obligatoire pour une mutation')
  })
})
