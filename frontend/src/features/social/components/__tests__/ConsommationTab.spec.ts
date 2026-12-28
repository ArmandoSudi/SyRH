import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import SelectButton from 'primevue/selectbutton'
import ToastService from 'primevue/toastservice'

import * as api from '@/features/social/api/consommation'
import type { Consommation } from '@/features/social/api/consommation'
import { fetchPrestataires } from '@/features/social/api/prestataires'
import ConsommationTab from '@/features/social/components/ConsommationTab.vue'
import { ApiError, telecharger } from '@/shared/utils/http'

vi.mock('@/features/social/api/consommation', () => ({
  fetchConsommation: vi.fn<typeof api.fetchConsommation>(),
  fetchConsommationExcel: vi.fn<typeof api.fetchConsommationExcel>(),
}))
vi.mock('@/features/social/api/prestataires', () => ({
  fetchPrestataires: vi.fn<typeof fetchPrestataires>(),
}))
vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof import('@/shared/utils/http')>()),
  telecharger: vi.fn<typeof telecharger>(),
}))

const LUE: Consommation = {
  count: 1,
  results: [
    {
      cle: '7',
      nom: 'Kabongo Jean',
      detail: 'ARPTC/0001/2008',
      agent: 7,
      bons: 2,
      actes: 3,
      montants: { USD: '40.00', CDF: '0.00' },
    },
  ],
  totaux: { USD: '30.00', CDF: '0.00' },
  reductions: { USD: '10.00', CDF: '0.00' },
}
const t = (nom: string) => `[data-test=${nom}]`
async function monter() {
  const w = mount(ConsommationTab, { global: { plugins: [PrimeVue, ToastService] } })
  await flushPromises()
  return w
}
const derniere = () => vi.mocked(api.fetchConsommation).mock.lastCall!

beforeEach(() => {
  vi.useFakeTimers({ now: new Date(2026, 10, 15), toFake: ['Date'] })
  window.matchMedia = vi.fn<typeof window.matchMedia>().mockReturnValue({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  } as unknown as MediaQueryList)
  vi.mocked(api.fetchConsommation).mockResolvedValue(LUE)
  vi.mocked(fetchPrestataires).mockResolvedValue([])
})
afterEach(() => {
  vi.useRealTimers()
  vi.clearAllMocks()
})

describe('the medical consumption', () => {
  it('reads the year by agent, with the totals', async () => {
    const w = await monter()
    const demande = {
      groupe: 'agent',
      du: '2026-01',
      au: '2026-11',
      prestataire: null,
      agent: null,
    }
    expect(derniere()).toEqual([demande, 1])
    expect(w.get(t('consommation-totaux')).text()).toContain('30,00 USD')
    expect(w.get(t('consommation-reduction')).text()).toContain('10,00 USD')
    expect(w.get(t('consommation')).text()).toContain('ARPTC/0001/2008')
  })

  it('opens the beneficiaries of an agent, then goes back', async () => {
    const w = await monter()
    await w.get(t('consommation-ouvrir')).trigger('click')
    await flushPromises()
    expect(derniere()[0]).toMatchObject({ groupe: 'beneficiaire', agent: 7 })
    expect(w.get(t('consommation-agent')).text()).toContain('Kabongo Jean')
    await w.get(t('consommation-retour')).trigger('click')
    expect(derniere()[0]).toMatchObject({ groupe: 'agent', agent: null })
  })

  it('reads another way and another period', async () => {
    const w = await monter()
    const rang = { ...LUE.results[0]!, cle: '2026-11', nom: '11/2026', detail: '', agent: null }
    vi.mocked(api.fetchConsommation).mockResolvedValue({ ...LUE, results: [rang] })
    w.findComponent(SelectButton).vm.$emit('update:modelValue', 'mois')
    await flushPromises()
    expect(derniere()[0].groupe).toBe('mois')
    expect(w.get(t('consommation')).text()).toContain('novembre 2026')
    w.findComponent(DatePicker).vm.$emit('update:modelValue', new Date(2026, 9, 1))
    await flushPromises()
    expect(derniere()[0].du).toBe('2026-10')
  })

  it('gives the file of what is on screen', async () => {
    const w = await monter()
    vi.mocked(api.fetchConsommationExcel).mockResolvedValue({ nom: 'c.xlsx', contenu: new Blob() })
    await w.get(t('consommation-excel')).trigger('click')
    await flushPromises()
    expect(api.fetchConsommationExcel).toHaveBeenCalledWith(derniere()[0])
    expect(telecharger).toHaveBeenCalled()
  })

  it('says when nothing was spent, or could not be read', async () => {
    vi.mocked(api.fetchConsommation).mockResolvedValue({ ...LUE, count: 0, results: [] })
    const w = await monter()
    expect(w.find(t('consommation-vide')).exists()).toBe(true)
    expect(w.get(t('consommation-excel')).attributes('disabled')).toBeDefined()
    vi.mocked(api.fetchConsommation).mockRejectedValue(new ApiError(500, 'HTTP 500'))
    const autre = await monter()
    expect(autre.find(t('consommation-erreur')).exists()).toBe(true)
  })
})
