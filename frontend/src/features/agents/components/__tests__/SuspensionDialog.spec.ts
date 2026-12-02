import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/suspensions'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import SuspensionDialog from '../SuspensionDialog.vue'

vi.mock('@/features/agents/api/suspensions')
vi.mock('@/features/referentiels/api/referentiels')

const PERIODE: api.PeriodeSuspension = {
  id: 31,
  type_suspension: 1,
  type_code: 'DISPO',
  type_nom: 'Mise en disponibilité',
  evenement: 'disponibilite',
  duree_max_mois: 24,
  renouvellements_max: 1,
  date_debut: '2024-01-01',
  date_fin: '2025-12-31',
  renouvelle: null,
  reference_decision: 'DEC/S/1',
  date_decision: '2023-12-15',
  operation: null,
}

async function open(
  props: { suspension?: api.PeriodeSuspension; renouvelle?: api.PeriodeSuspension } = {},
) {
  const wrapper = mount(SuspensionDialog, {
    props: {
      agentId: 7,
      suspension: props.suspension ?? null,
      renouvelle: props.renouvelle ?? null,
      visible: false,
    },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('SuspensionDialog', () => {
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
    const type = (id: number, code: string, nom: string, extra = {}) =>
      ({
        id,
        code,
        nom,
        evenement: code === 'DISPO' ? 'disponibilite' : 'detachement',
        duree_max_mois: null,
        renouvellements_max: null,
        date_ouverture: '2015-01-01',
        date_fermeture: null,
        ...extra,
      }) as referentiels.TypeSuspension
    vi.mocked(referentiels.fetchTypesSuspension).mockResolvedValue([
      type(1, 'DISPO', 'Mise en disponibilité', { duree_max_mois: 24, renouvellements_max: 1 }),
      type(2, 'DETA', 'Détachement'),
      type(3, 'OLD', 'Ancien type', { date_fermeture: '2020-01-01' }),
    ])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('offers the open types and shows the chosen type rules', async () => {
    const wrapper = await open()
    expect(document.body.textContent).toContain('Nouvelle suspension')
    const select = wrapper.findComponent({ name: 'Select' })
    expect((select.props('options') as { nom: string }[]).map((t) => t.nom)).toEqual([
      'Mise en disponibilité',
      'Détachement',
    ])
    await select.vm.$emit('update:modelValue', 1)
    await flushPromises()
    expect(el('s-regles').textContent).toContain('24 mois au plus par période')
    expect(el('s-regles').textContent).toContain('1 renouvellement(s) au plus')
  })

  it('renews with the same type from the next day, and shows the limit refusal', async () => {
    vi.mocked(api.ajouterSuspension).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        renouvelle: [
          'Mise en disponibilité se renouvelle 1 fois au plus : la limite est atteinte.',
        ],
      }),
    )
    const wrapper = await open({ renouvelle: PERIODE })
    expect(document.body.textContent).toContain('Renouveler la suspension')
    expect(wrapper.findComponent({ name: 'Select' }).props('disabled')).toBe(true)
    el('suspension-enregistrer').click()
    await flushPromises()
    expect(api.ajouterSuspension).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ type_suspension: 1, date_debut: '2026-01-01', renouvelle: 31 }),
    )
    expect(el('suspension-renouvellement-erreur').textContent).toContain('la limite est atteinte')
  })

  it('corrects a period and shows field errors and the general refusal', async () => {
    const body = {
      date_fin: ['Une période de mise en disponibilité dure au plus 24 mois.'],
      non_field_errors: ['Cette saisie est en cours de validation.'],
    }
    vi.mocked(api.corrigerSuspension).mockRejectedValue(
      new ApiError(400, body.non_field_errors[0]!, { date_fin: body.date_fin }, body),
    )
    await open({ suspension: PERIODE })
    expect(document.body.textContent).toContain('Corriger la suspension')
    el('suspension-enregistrer').click()
    await flushPromises()
    expect(api.corrigerSuspension).toHaveBeenCalledWith(7, 31, {
      type_suspension: 1,
      date_debut: '2024-01-01',
      date_fin: '2025-12-31',
      renouvelle: null,
      reference_decision: 'DEC/S/1',
      date_decision: '2023-12-15',
    })
    expect(document.body.textContent).toContain('au plus 24 mois')
    expect(el('suspension-erreur').textContent).toContain('en cours de validation')
  })
})
