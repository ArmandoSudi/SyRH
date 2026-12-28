import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import * as alertesApi from '@/features/alertes/api/alertes'
import * as authApi from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/referentiels/api/referentiels'
import type { TypeAlerte } from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import TypesAlerteTable from '../TypesAlerteTable.vue'

vi.mock('@/features/auth/api/auth')
vi.mock('@/features/alertes/api/alertes', async (original) => ({
  ...(await original<typeof alertesApi>()),
  fetchDerniereExecution: vi.fn<typeof alertesApi.fetchDerniereExecution>(),
}))
vi.mock('@/features/referentiels/api/referentiels', async (original) => ({
  ...(await original<typeof api>()),
  fetchTypesAlerte: vi.fn<typeof api.fetchTypesAlerte>(),
  fetchGroupesAlerte: vi.fn<typeof api.fetchGroupesAlerte>(),
  corrigerTypeAlerte: vi.fn<typeof api.corrigerTypeAlerte>(),
}))

const TYPE: TypeAlerte = {
  id: 1,
  code: 'ENFANT_LIMITE_AGE',
  nom: "Enfant atteignant la limite d'âge",
  delais_jours: [90, 30],
  actif: true,
  groupes: [2, 3],
  groupes_noms: ['Administration du personnel', 'Direction RH'],
}

async function mountAs(permissions: string[]) {
  vi.mocked(authApi.login).mockResolvedValue({
    id: 1,
    username: 'u',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Profil'],
    permissions,
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  })
  await useAuthStore().login('u', 'p')
  const wrapper = mount(TypesAlerteTable, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

describe('TypesAlerteTable', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.mocked(api.fetchTypesAlerte).mockResolvedValue([TYPE])
    vi.mocked(api.fetchGroupesAlerte).mockResolvedValue([
      { id: 2, name: 'Administration du personnel' },
      { id: 3, name: 'Direction RH' },
      { id: 4, name: 'Auditeur' },
    ])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('lists each type with its lead times, recipients and state (alert engine D5)', async () => {
    const wrapper = await mountAs([])
    const row = wrapper.get('[data-test="types-alerte"] tbody tr').text()
    expect(row).toContain("Enfant atteignant la limite d'âge")
    expect(row).toContain('90 j')
    expect(row).toContain('30 j')
    expect(row).toContain('Administration du personnel, Direction RH')
    expect(row).toContain('Actif')
  })

  it('shows the last run beside the types, with the error for the administrator (D18)', async () => {
    vi.mocked(alertesApi.fetchDerniereExecution).mockResolvedValue({
      id: 1,
      jour: '2026-12-03',
      debut: '2026-12-03T06:00:00+01:00',
      fin: null,
      etat: 'echouee',
      etat_libelle: 'Échoué',
      totaux: { ouvertes: 0, echues: 0, resolues: 0 },
      avertissements: [],
      erreur: 'RuntimeError: boom',
    })
    const wrapper = await mountAs([])
    expect(wrapper.get('[data-test="alertes-calcul"]').text()).toContain('échoué')
    expect(wrapper.get('[data-test="alertes-erreur"]').text()).toBe('RuntimeError: boom')
  })

  it('offers no edit button to a reader (D19)', async () => {
    const wrapper = await mountAs([])
    expect(wrapper.find('[data-test="type-alerte-modifier"]').exists()).toBe(false)
  })

  it('lets an editor change the lead times', async () => {
    vi.mocked(api.corrigerTypeAlerte).mockResolvedValue({ ...TYPE, delais_jours: [120, 60, 30] })
    const wrapper = await mountAs(['referentiels.change_typealerte'])
    await wrapper.get('[data-test="type-alerte-modifier"]').trigger('click')
    await wrapper.get('[data-test="type-alerte-delais"]').setValue('120, 60 30')
    await wrapper.get('[data-test="type-alerte-form"]').trigger('submit')
    await flushPromises()
    expect(api.corrigerTypeAlerte).toHaveBeenCalledWith(1, {
      nom: TYPE.nom,
      delais_jours: [120, 60, 30],
      actif: true,
      groupes: [2, 3],
    })
    expect(wrapper.get('[data-test="types-alerte"] tbody tr').text()).toContain('120 j')
  })

  it('refuses lead times that are not numbers before sending', async () => {
    const wrapper = await mountAs(['referentiels.change_typealerte'])
    await wrapper.get('[data-test="type-alerte-modifier"]').trigger('click')
    await wrapper.get('[data-test="type-alerte-delais"]').setValue('90, trente')
    await wrapper.get('[data-test="type-alerte-form"]').trigger('submit')
    await flushPromises()
    expect(api.corrigerTypeAlerte).not.toHaveBeenCalled()
    expect(wrapper.get('[data-test="type-alerte-delais-erreur"]').text()).toContain('nombres')
  })

  it("shows the server's refusal on the field", async () => {
    vi.mocked(api.corrigerTypeAlerte).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        delais_jours: ['Chaque délai est un nombre de jours de 1 à 730.'],
      }),
    )
    const wrapper = await mountAs(['referentiels.change_typealerte'])
    await wrapper.get('[data-test="type-alerte-modifier"]').trigger('click')
    await wrapper.get('[data-test="type-alerte-delais"]').setValue('900')
    await wrapper.get('[data-test="type-alerte-form"]').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[data-test="type-alerte-delais-erreur"]').text()).toBe(
      'Chaque délai est un nombre de jours de 1 à 730.',
    )
  })
})

describe('lireDelais', () => {
  it('reads commas, spaces and semicolons', () => {
    expect(api.lireDelais('90, 30')).toEqual([90, 30])
    expect(api.lireDelais(' 120 60;30 ')).toEqual([120, 60, 30])
    expect(api.lireDelais('90, x')).toBeNull()
    expect(api.lireDelais('')).toEqual([])
  })
})
