import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/sanctions'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import DistinctionDialog from '../DistinctionDialog.vue'
import SanctionDialog from '../SanctionDialog.vue'

vi.mock('@/features/agents/api/sanctions')
vi.mock('@/features/referentiels/api/referentiels')

const PERIODE = { date_ouverture: '2015-01-01', date_fermeture: null }
const DOC = { type_document: 2, type_document_libelle: 'DEC — Décision' }

const MISE_A_PIED: api.Sanction = {
  id: 61,
  type: 3,
  type_code: 'MAP',
  type_nom: 'Mise à pied',
  retenue: true,
  datee: true,
  date_effet: '2025-03-10',
  motif: 'Abandon de poste',
  taux_retenue: 100,
  mois_retenue: 1,
  fin_retenue: '2025-04-10',
  date_fin: '2025-03-24',
  reference_decision: 'DEC/SAN/7',
  date_decision: '2025-03-01',
  operation: null,
}

async function open(
  component: typeof SanctionDialog | typeof DistinctionDialog,
  props: Record<string, unknown>,
) {
  const wrapper = mount(component as typeof SanctionDialog, {
    props: { agentId: 7, visible: false, sanction: null, ...props } as never,
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('SanctionDialog and DistinctionDialog', () => {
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
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    vi.mocked(referentiels.fetchTypesSanction).mockResolvedValue([
      { id: 1, code: 'BLA', nom: 'Blâme', retenue: false, datee: false, ...DOC, ...PERIODE },
      { id: 2, code: 'RET', nom: 'Retenue', retenue: true, datee: false, ...DOC, ...PERIODE },
      { id: 3, code: 'MAP', nom: 'Mise à pied', retenue: true, datee: true, ...DOC, ...PERIODE },
      {
        id: 4,
        code: 'OLD',
        nom: 'Ancien',
        retenue: false,
        datee: false,
        ...DOC,
        date_ouverture: '2015-01-01',
        date_fermeture: '2020-01-01',
      },
    ])
    vi.mocked(referentiels.fetchTypesDistinction).mockResolvedValue([
      { id: 1, code: 'FEL', nom: 'Félicitations', montant: false, ...DOC, ...PERIODE },
      { id: 2, code: 'PRX', nom: 'Prime', montant: true, ...DOC, ...PERIODE },
    ])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('offers the open types and shows the fields the type asks for (D6)', async () => {
    const wrapper = await open(SanctionDialog, { sanction: null })
    expect(document.body.textContent).toContain('Nouvelle sanction')
    const select = wrapper.findComponent({ name: 'Select' })
    expect((select.props('options') as { nom: string }[]).map((t) => t.nom)).toEqual([
      'Blâme',
      'Retenue',
      'Mise à pied',
    ])
    expect(el('sa-taux')).toBeNull()
    await select.vm.$emit('update:modelValue', 2)
    await flushPromises()
    expect(el('sa-taux')).not.toBeNull()
    expect(el('sa-mois')).not.toBeNull()
    expect(el('sa-date-fin')).toBeNull()
    await select.vm.$emit('update:modelValue', 3)
    await flushPromises()
    expect(el('sa-date-fin')).not.toBeNull()
  })

  it('corrects a mise à pied and shows the errors on their field', async () => {
    const body = { taux_retenue: ['La retenue est comprise entre 1 et 100 %.'] }
    vi.mocked(api.corrigerSanction).mockRejectedValue(new ApiError(400, 'Requête invalide', body))
    await open(SanctionDialog, { sanction: MISE_A_PIED })
    expect(document.body.textContent).toContain('Corriger la sanction')
    el('sanction-enregistrer').click()
    await flushPromises()
    expect(api.corrigerSanction).toHaveBeenCalledWith(7, 61, {
      type: 3,
      date_effet: '2025-03-10',
      motif: 'Abandon de poste',
      taux_retenue: 100,
      mois_retenue: 1,
      date_fin: '2025-03-24',
      reference_decision: 'DEC/SAN/7',
      date_decision: '2025-03-01',
    })
    expect(document.body.textContent).toContain('entre 1 et 100 %')
  })

  it('sends a distinction with its amount only when the type has one', async () => {
    vi.mocked(api.ajouterDistinction).mockResolvedValue({ id: 1 } as api.Distinction)
    const wrapper = await open(DistinctionDialog, { distinction: null })
    expect(document.body.textContent).toContain('Nouvelle distinction')
    const select = wrapper.findComponent({ name: 'Select' })
    expect(el('di-montant')).toBeNull()
    await select.vm.$emit('update:modelValue', 2)
    await flushPromises()
    expect(el('di-montant')).not.toBeNull()
    await select.vm.$emit('update:modelValue', 1)
    await flushPromises()
    el('distinction-enregistrer').click()
    await flushPromises()
    expect(api.ajouterDistinction).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ type: 1, montant: null }),
    )
    expect(wrapper.emitted('enregistre')).toHaveLength(1)
    expect(wrapper.emitted('update:visible')).toEqual([[false]])
  })

  it('shows a refusal outside any field', async () => {
    vi.mocked(api.ajouterDistinction).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        agent: ["L'agent est sorti : rien ne peut être saisi après cette date."],
      }),
    )
    await open(DistinctionDialog, { distinction: null })
    el('distinction-enregistrer').click()
    await flushPromises()
    expect(el('di-erreur').textContent).toContain('rien ne peut être saisi')
  })
})
