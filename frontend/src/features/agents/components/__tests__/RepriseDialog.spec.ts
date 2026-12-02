import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/suspensions'
import { ApiError } from '@/shared/utils/http'

import RepriseDialog from '../RepriseDialog.vue'

vi.mock('@/features/agents/api/suspensions')

const PERIODE: api.PeriodeSuspension = {
  id: 32,
  type_suspension: 2,
  type_code: 'DETA',
  type_nom: 'Détachement',
  evenement: 'detachement',
  duree_max_mois: null,
  renouvellements_max: null,
  date_debut: '2025-01-01',
  date_fin: '2025-12-31',
  renouvelle: null,
  reference_decision: 'DEC/S/2',
  date_decision: '2024-12-15',
  operation: null,
}

async function open(reprise: api.Reprise | null = null) {
  const wrapper = mount(RepriseDialog, {
    props: { agentId: 7, periode: PERIODE, reprise, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('RepriseDialog', () => {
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
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('names the period it ends and sends the reprise for it', async () => {
    vi.mocked(api.ajouterReprise).mockResolvedValue({
      id: 5,
      suspension: 32,
      type_nom: 'Détachement',
      suspension_debut: '2025-01-01',
      date_reprise: '2026-01-15',
      reference_decision: '',
      date_decision: null,
      operation: null,
    })
    const wrapper = await open()
    expect(el('reprise-periode').textContent).toContain('Fin de la suspension (Détachement)')
    el('reprise-enregistrer').click()
    await flushPromises()
    expect(api.ajouterReprise).toHaveBeenCalledWith(7, {
      suspension: 32,
      date_reprise: null,
      reference_decision: '',
      date_decision: null,
    })
    expect(wrapper.emitted('enregistre')).toHaveLength(1)
  })

  it('shows a refusal on the suspension as a general message', async () => {
    vi.mocked(api.ajouterReprise).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        suspension: ['La suspension doit d’abord être validée.'],
        date_reprise: ['Ce champ est obligatoire.'],
      }),
    )
    await open()
    el('reprise-enregistrer').click()
    await flushPromises()
    expect(el('reprise-erreur').textContent).toContain('d’abord être validée')
    expect(document.body.textContent).toContain('Ce champ est obligatoire.')
  })
})
