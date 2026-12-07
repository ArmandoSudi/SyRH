import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/absences'
import type { AbsenceListe } from '@/features/agents/api/absences'
import * as referentiels from '@/features/referentiels/api/referentiels'

import AbsencesView from '../AbsencesView.vue'

vi.mock('@/features/agents/api/absences', async (original) => ({
  ...(await original<typeof api>()),
  fetchAbsences: vi.fn<typeof api.fetchAbsences>(),
}))
vi.mock('@/features/referentiels/api/referentiels')

const LIGNE: AbsenceListe = {
  id: 1,
  agent: 12,
  matricule: 'ARPTC/0012',
  agent_nom: 'Mukendi Ilunga Paul',
  unite_nom: 'Bureau Carrière',
  type: 3,
  type_code: 'MAL',
  type_nom: 'Maladie',
  effet_paie: 'retenue_salaire',
  nature: 'maladie',
  avec_validation: true,
  piece_exigee: 'CMD',
  date_debut: '2025-03-10',
  date_fin: '2025-03-14',
  date_fin_reelle: '2025-03-11',
  fin_effective: '2025-03-11',
  duree: 2,
  motif: '',
  statut: 'validee',
  statut_libelle: 'Validée',
  date_annulation: null,
  motif_annulation: '',
  annule_par_nom: null,
}

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/agents/absences', component: AbsencesView },
      { path: '/agents/:id(\\d+)', name: 'agents-fiche', component: { template: '<div />' } },
    ],
  })
  await router.push('/agents/absences')
  await router.isReady()
  const wrapper = mount(AbsencesView, {
    global: { plugins: [PrimeVue, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, router }
}

describe('AbsencesView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.mocked(api.fetchAbsences).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [LIGNE],
    })
    vi.mocked(referentiels.fetchTypesAbsence).mockResolvedValue([])
    vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('lists the absences with the actual end and links to the fiche at its absences', async () => {
    const { wrapper } = await mountView()
    expect(api.fetchAbsences).toHaveBeenCalledWith({ page: 1, taille: 25 })
    expect(wrapper.find('[data-test="absences-compte"]').text()).toContain('1 absence')
    const text = wrapper.find('[data-test="absences"]').text()
    expect(text).toContain('Maladie')
    expect(text).toContain('10/03/2025 → 11/03/2025')
    expect(text).toContain('prévue au 14/03/2025')
    expect(text).toContain('2 jours')
    const lien = wrapper.find('[data-test="absences-agent"]')
    expect(lien.attributes('href')).toBe('/agents/12#absences')
  })

  it('filters by status and by text, back to the first page', async () => {
    const { wrapper } = await mountView()
    const statut = wrapper
      .findAllComponents({ name: 'Select' })
      .find((s) => s.attributes('data-test') === 'absences-statut')!
    await statut.vm.$emit('update:modelValue', 'validee')
    await flushPromises()
    expect(api.fetchAbsences).toHaveBeenLastCalledWith({ page: 1, statut: 'validee', taille: 25 })
    await wrapper.find('[data-test="absences-q"]').setValue('mukendi')
    await vi.advanceTimersByTimeAsync(350)
    await flushPromises()
    expect(api.fetchAbsences).toHaveBeenLastCalledWith({
      page: 1,
      statut: 'validee',
      q: 'mukendi',
      taille: 25,
    })
    expect(wrapper.find('[data-test="absences-effacer"]').exists()).toBe(true)
  })
})
