import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'

import * as api from '@/features/paie/api/quotesParts'
import type { QuotesParts } from '@/features/paie/api/quotesParts'
import { ApiError } from '@/shared/utils/http'

import QuotesPartsDialog from '../QuotesPartsDialog.vue'

vi.mock('@/features/paie/api/quotesParts')

const LUES: QuotesParts = {
  blocage: '',
  agents: [
    { agent: 7, matricule: 'B/1', nom: 'Kabongo Jean', usd: '8.00', cdf: '0.00', en_service: true },
    { agent: 8, matricule: 'B/2', nom: 'Ngoy Anne', usd: '4.00', cdf: '900.00', en_service: false },
  ],
  rubriques: [{ id: 3, code: 'QPS', libelle: 'Quote-part des soins' }],
}
const corps = (nom: string) => document.body.querySelector<HTMLElement>(`[data-test=${nom}]`)
let monte: ReturnType<typeof mount> | undefined
async function ouvrir(lues = LUES) {
  vi.mocked(api.fetchQuotesParts).mockResolvedValue(lues)
  monte = mount(QuotesPartsDialog, {
    props: { visible: false, mois: '2026-11' },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await monte.setProps({ visible: true })
  await flushPromises()
  return monte
}
const envoyer = async () => {
  corps('quotes-dialog')!.querySelector('form')!.dispatchEvent(new Event('submit'))
  await flushPromises()
}

beforeEach(() => {
  window.matchMedia = vi.fn<typeof window.matchMedia>().mockReturnValue({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  } as unknown as MediaQueryList)
})
afterEach(() => {
  monte?.unmount()
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe("the agents' share of the care", () => {
  it('takes them under the only deduction, naming who is left', async () => {
    const w = await ouvrir()
    expect(corps('quotes')!.textContent).toContain('Kabongo Jean')
    expect(corps('quotes-absent')).not.toBeNull()
    expect(corps('quotes-taux')).toBeNull()
    vi.mocked(api.reprendreQuotesParts).mockResolvedValue({
      saisies: 1,
      absents: ['Ngoy Anne'],
      deja: [],
    })
    await envoyer()
    expect(api.reprendreQuotesParts).toHaveBeenCalledWith({
      mois: '2026-11',
      rubrique: 3,
      taux: null,
    })
    expect(w.emitted('fait')![0]![0]).toContain('Ngoy Anne')
  })

  it('asks for the rate of the day when some are in francs', async () => {
    const [un] = LUES.agents
    const w = await ouvrir({ ...LUES, agents: [{ ...un!, cdf: '28000.00' }] })
    vi.mocked(api.reprendreQuotesParts).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { taux: ['Indiquez le taux du jour.'] }, {}),
    )
    await envoyer()
    expect(corps('quotes-dialog')!.textContent).toContain('Indiquez le taux du jour.')
    w.findComponent(InputNumber).vm.$emit('update:modelValue', 2800)
    await envoyer()
    expect(api.reprendreQuotesParts).toHaveBeenLastCalledWith(
      expect.objectContaining({ taux: '2800.00' }),
    )
  })

  it('says when there is nothing to take, or no deduction to take it under', async () => {
    await ouvrir({ ...LUES, agents: [] })
    expect(corps('quotes-vide')).not.toBeNull()
    monte!.unmount()
    await ouvrir({ ...LUES, rubriques: [] })
    expect(corps('quotes-reprendre')).toBeNull()
  })
})
