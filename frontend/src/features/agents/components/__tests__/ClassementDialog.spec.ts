import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/classements'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import ClassementDialog from '../ClassementDialog.vue'

vi.mock('@/features/agents/api/classements')
vi.mock('@/features/referentiels/api/referentiels')

const periode = { date_ouverture: '2015-01-01', date_fermeture: null }
const PRECEDENT: api.ClassementPrecedent = {
  id: 1,
  echelon: 200,
  grade: 20,
  grade_code: 'A2',
  grade_nom: 'Attaché',
  echelon_numero: 1,
  date_effet: '2018-01-01',
}

async function open(classement: api.ClassementHistorique | null = null) {
  const wrapper = mount(ClassementDialog, {
    props: { agentId: 7, classement, precedent: PRECEDENT, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('ClassementDialog', () => {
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
    vi.mocked(referentiels.fetchCategories).mockResolvedValue([
      { id: 2, code: 'A', nom: 'Cadres', rang: 2, ...periode },
    ] as referentiels.Categorie[])
    vi.mocked(referentiels.fetchGrades).mockResolvedValue([
      { id: 20, categorie: 2, code: 'A2', nom: 'Attaché', rang: 1, ...periode },
      { id: 21, categorie: 2, code: 'A1', nom: 'Attaché principal', rang: 2, ...periode },
      { id: 19, categorie: 2, code: 'A3', nom: 'Attaché adjoint', rang: 0, ...periode },
    ] as referentiels.Grade[])
    vi.mocked(referentiels.fetchEchelons).mockResolvedValue([
      { id: 190, grade: 19, numero: 9, libelle: 'A3 — Échelon 9', ...periode },
      { id: 200, grade: 20, numero: 1, libelle: 'A2 — Échelon 1', ...periode },
      { id: 201, grade: 20, numero: 2, libelle: 'A2 — Échelon 2', ...periode },
      { id: 210, grade: 21, numero: 1, libelle: 'A1 — Échelon 1', ...periode },
    ] as referentiels.Echelon[])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows the previous classification and offers only higher grades', async () => {
    const wrapper = await open()
    expect(document.body.textContent).toContain('Nouveau classement')
    expect(el('classement-precedent').textContent).toContain('A2 — Attaché')
    expect(referentiels.fetchGrades).toHaveBeenCalledWith({ toutes: true })
    const [grade] = wrapper.findAllComponents({ name: 'Select' })
    const options = grade!.props('options') as { code: string }[]
    expect(options.map((g) => g.code)).toEqual(['A2', 'A1'])
  })

  it('marks the decision required for a grade change, not for an advancement', async () => {
    const wrapper = await open({
      id: 2,
      echelon: 201,
      echelon_numero: 2,
      grade: 20,
      grade_code: 'A2',
      grade_nom: 'Attaché',
      categorie_code: 'A',
      date_effet: '2023-01-01',
      reference_decision: '',
      date_decision: null,
      precedent: PRECEDENT,
      genre: 'avancement',
      operation: null,
    })
    expect(document.body.textContent).toContain('Corriger le classement')
    expect(el('c-decision-requise')).toBeNull()
    await wrapper.setProps({
      classement: {
        id: 2,
        echelon: 210,
        echelon_numero: 1,
        grade: 21,
        grade_code: 'A1',
        grade_nom: 'Attaché principal',
        categorie_code: 'A',
        date_effet: '2023-01-01',
        reference_decision: '',
        date_decision: null,
        precedent: PRECEDENT,
        genre: 'promotion',
        operation: null,
      },
    })
    await wrapper.setProps({ visible: false })
    await wrapper.setProps({ visible: true })
    await flushPromises()
    expect(el('c-decision-requise')).not.toBeNull()
  })

  it('sends a correction and shows the server messages under their fields', async () => {
    vi.mocked(api.corrigerClassement).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        reference_decision: ['La référence de la décision est obligatoire pour une promotion.'],
        __all__: ['Un changement de classement de cet agent est déjà en cours.'],
      }),
    )
    await open({
      id: 2,
      echelon: 210,
      echelon_numero: 1,
      grade: 21,
      grade_code: 'A1',
      grade_nom: 'Attaché principal',
      categorie_code: 'A',
      date_effet: '2023-01-01',
      reference_decision: '',
      date_decision: null,
      precedent: PRECEDENT,
      genre: 'promotion',
      operation: null,
    })
    el('classement-enregistrer').click()
    await flushPromises()
    expect(api.corrigerClassement).toHaveBeenCalledWith(7, 2, {
      echelon: 210,
      date_effet: '2023-01-01',
      reference_decision: '',
      date_decision: null,
    })
    expect(document.body.textContent).toContain(
      'La référence de la décision est obligatoire pour une promotion.',
    )
    expect(el('classement-erreur').textContent).toContain('déjà en cours')
  })
})
