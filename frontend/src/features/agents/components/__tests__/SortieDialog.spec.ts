import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/sortie'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import SortieDialog from '../SortieDialog.vue'

vi.mock('@/features/agents/api/sortie')
vi.mock('@/features/referentiels/api/referentiels')

async function open(sortie: api.Sortie | null = null) {
  const wrapper = mount(SortieDialog, {
    props: { agentId: 7, sortie, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('SortieDialog', () => {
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
    const motif = (
      id: number,
      code: string,
      nom: string,
      fermeture: string | null = null,
      agents = true,
    ) =>
      ({
        id,
        code,
        nom,
        type_document: 1,
        type_document_libelle: `DOC — Pièce de ${nom}`,
        retraite: code.startsWith('RET'),
        deces: code === 'DCD',
        date_ouverture: '2015-01-01',
        date_fermeture: fermeture,
        agents,
        stagiaires: !agents,
        consultants: false,
      }) as referentiels.MotifSortie
    vi.mocked(referentiels.fetchMotifsSortie).mockResolvedValue([
      motif(1, 'RET-AGE', 'Retraite pour limite d’âge'),
      motif(2, 'DCD', 'Décès'),
      motif(3, 'OLD', 'Ancien motif', '2020-01-01'),
      motif(4, 'FIN-STA', 'Fin de stage', null, false),
    ])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('offers the open reasons and names the required piece', async () => {
    const wrapper = await open()
    expect(document.body.textContent).toContain('Enregistrer la sortie')
    const select = wrapper.findComponent({ name: 'Select' })
    expect((select.props('options') as { nom: string }[]).map((m) => m.nom)).toEqual([
      'Retraite pour limite d’âge',
      'Décès',
    ])
    await select.vm.$emit('update:modelValue', 2)
    await flushPromises()
    expect(el('so-piece').textContent).toContain('Pièce de Décès')
  })

  it('keeps showing the reason of an exit already recorded, even if no longer for agents', async () => {
    const wrapper = await open({
      id: 9,
      motif: 4,
      motif_code: 'FIN-STA',
      motif_nom: 'Fin de stage',
      retraite: false,
      deces: false,
      date_sortie: '2025-06-30',
      reference_decision: 'DEC/1',
      date_decision: '2025-05-15',
      operation: null,
      ayants_droit: [],
    })
    const select = wrapper.findComponent({ name: 'Select' })
    expect((select.props('options') as { code: string }[]).map((m) => m.code)).toEqual([
      'RET-AGE',
      'DCD',
      'FIN-STA',
    ])
  })

  it('shows the server refusal under its field', async () => {
    vi.mocked(api.enregistrerSortie).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        date_sortie: ['La sortie ne peut pas précéder la dernière saisie du dossier.'],
      }),
    )
    await open()
    el('sortie-enregistrer').click()
    await flushPromises()
    expect(api.enregistrerSortie).toHaveBeenCalledWith(7, {
      motif: null,
      date_sortie: null,
      reference_decision: '',
      date_decision: null,
    })
    expect(document.body.textContent).toContain('ne peut pas précéder la dernière saisie')
  })
})
