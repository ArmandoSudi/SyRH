import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import * as alertesApi from '@/features/alertes/api/alertes'
import * as authApi from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'

import DashboardView from '../DashboardView.vue'

vi.mock('@/features/auth/api/auth')
vi.mock('@/features/alertes/api/alertes')

async function mountWithGroups(groups: string[], permissions: string[] = [], recoit = false) {
  vi.mocked(authApi.login).mockResolvedValue({
    id: 1,
    username: 'u',
    first_name: '',
    last_name: '',
    email: '',
    groups,
    permissions,
    agent: null,
    recoit_alertes: recoit,
    resume_quotidien: true,
  })
  await useAuthStore().login('u', 'p')
  return mount(DashboardView, { global: { plugins: [PrimeVue], stubs: { RouterLink: true } } })
}

describe('DashboardView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })

  it('tells a user without profile to contact the administrator', async () => {
    const wrapper = await mountWithGroups([])

    expect(wrapper.get('[data-test="no-profile"]').text()).toContain('Aucun profil')
  })

  it('shows no notice to a user with a profile', async () => {
    const wrapper = await mountWithGroups(['Formation'])

    expect(wrapper.find('[data-test="no-profile"]').exists()).toBe(false)
  })

  it('shows « Mes alertes » to the users who receive alerts only', async () => {
    vi.mocked(alertesApi.fetchAlertes).mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    })
    const other = await mountWithGroups(['Rémunération'], ['accounts.access_agents'])
    expect(other.find('[data-test="mes-alertes"]').exists()).toBe(false)
    expect(other.find('[data-test="echeances-enfants"]').exists()).toBe(false)
    const recipient = await mountWithGroups(['Gestion de carrière'], [], true)
    expect(recipient.find('[data-test="mes-alertes"]').exists()).toBe(true)
  })
})
