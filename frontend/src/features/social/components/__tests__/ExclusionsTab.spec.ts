import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AutoComplete from 'primevue/autocomplete'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchCouverture } from '@/features/social/api/bons'
import * as api from '@/features/social/api/exclusions'
import type { Exclusion } from '@/features/social/api/exclusions'
import ExclusionsTab from '@/features/social/components/ExclusionsTab.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/social/api/exclusions', () => ({
  fetchExclusions: vi.fn<typeof api.fetchExclusions>(),
  saisirExclusion: vi.fn<typeof api.saisirExclusion>(),
  finirExclusion: vi.fn<typeof api.finirExclusion>(),
}))
vi.mock('@/features/social/api/bons', () => ({
  fetchCouverture: vi.fn<typeof fetchCouverture>(),
}))

const EXCLUSION: Exclusion = {
  id: 3,
  agent: 7,
  agent_nom: 'Kabongo Jean',
  matricule: 'B/0001',
  famille: false,
  personne: 'Kabongo Paul',
  date_debut: '2026-11-01',
  date_fin: null,
  motif: 'Abus',
  statut: 'validee',
  statut_libelle: 'Validée',
  rejet: null,
  en_cours: true,
  auteur: 'Mbuyi Anne',
}
const AGENT = { id: 7, matricule: 'B/0001', nom: 'Kabongo', postnom: '', prenom: 'Jean' }
const t = (nom: string) => `[data-test=${nom}]`
const corps = (nom: string) => document.body.querySelector<HTMLElement>(t(nom))
const envoyer = async (dialogue: string) => {
  corps(dialogue)!.querySelector('form')!.dispatchEvent(new Event('submit'))
  await flushPromises()
}

let monte: ReturnType<typeof mount> | undefined
async function monter(permissions = ['social.add_exclusion', 'social.change_exclusion']) {
  setActivePinia(createPinia())
  useAuthStore().user = { permissions } as never
  monte = mount(ExclusionsTab, {
    global: { plugins: [PrimeVue, ToastService] },
    attachTo: document.body,
  })
  await flushPromises()
  return monte
}

beforeEach(() => {
  window.matchMedia = vi.fn<typeof window.matchMedia>().mockReturnValue({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  } as unknown as MediaQueryList)
  vi.mocked(api.fetchExclusions).mockResolvedValue({ count: 1, results: [EXCLUSION] })
  vi.mocked(fetchCouverture).mockResolvedValue({
    refus: '',
    personnes: [
      { lien: 'agent', lien_libelle: 'Agent', id: 7, nom: 'Kabongo Jean' },
      { lien: 'enfant', lien_libelle: 'Enfant', id: 4, nom: 'Kabongo Paul' },
    ],
  } as never)
})
afterEach(() => {
  monte?.unmount()
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('the exclusions from medical cover', () => {
  it('lists who is excluded, and only reads for the Direction RH', async () => {
    const w = await monter([])
    expect(w.text()).toContain('Kabongo Paul')
    expect(w.text()).toContain('Depuis le 01/11/2026, sans fin')
    expect(w.get(t('exclusion-statut')).text()).toBe('En cours')
    expect(corps('exclusions-nouvelle')).toBeNull()
    expect(corps('exclusion-finir')).toBeNull()
  })

  it('gives the reason of a rejection', async () => {
    const rejetee = { ...EXCLUSION, statut: 'rejetee', en_cours: false, rejet: 'Sans preuve' }
    vi.mocked(api.fetchExclusions).mockResolvedValue({ count: 1, results: [rejetee as Exclusion] })
    const w = await monter()
    expect(w.text()).toContain('Sans preuve')
    expect(corps('exclusion-finir')).toBeNull()
  })

  it('submits a person, or the whole family', async () => {
    const w = await monter()
    for (const [choix, attendu] of [
      ['enfant:4', { famille: false, conjoint: null, enfant: 4 }],
      ['famille', { famille: true, conjoint: null, enfant: null }],
    ] as const) {
      corps('exclusions-nouvelle')!.click()
      await flushPromises()
      w.findComponent(AutoComplete).vm.$emit('update:modelValue', AGENT)
      await flushPromises()
      await envoyer('exclusion-dialog')
      expect(corps('exclusion-dialog')!.textContent).toContain('Choisissez qui est exclu.')
      w.findComponent(Select).vm.$emit('update:modelValue', choix)
      const motif = corps('exclusion-motif') as HTMLTextAreaElement
      motif.value = ' Abus '
      motif.dispatchEvent(new Event('input'))
      vi.mocked(api.saisirExclusion).mockResolvedValue(EXCLUSION)
      await envoyer('exclusion-dialog')
      expect(api.saisirExclusion).toHaveBeenLastCalledWith(
        expect.objectContaining({ agent: 7, motif: 'Abus', date_fin: null, ...attendu }),
      )
    }
  })

  it('ends one, or says why it cannot', async () => {
    const w = await monter()
    corps('exclusion-finir')!.click()
    await flushPromises()
    w.findComponent(DatePicker).vm.$emit('update:modelValue', new Date(2026, 11, 31))
    vi.mocked(api.finirExclusion).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', { date_fin: ['Cette exclusion finit déjà.'] }, {}),
    )
    await envoyer('fin-dialog')
    expect(corps('fin-dialog')!.textContent).toContain('finit déjà')
    vi.mocked(api.finirExclusion).mockResolvedValue(EXCLUSION)
    await envoyer('fin-dialog')
    expect(api.finirExclusion).toHaveBeenLastCalledWith(3, '2026-12-31')
    expect(api.fetchExclusions).toHaveBeenCalledTimes(2)
  })
})
