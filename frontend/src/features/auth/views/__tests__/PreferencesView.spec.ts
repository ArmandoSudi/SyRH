import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import * as authApi from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'
import { ApiError } from '@/shared/utils/http'

import PreferencesView from '../PreferencesView.vue'

vi.mock('@/features/auth/api/auth')

function user(extra: Partial<authApi.User> = {}): authApi.User {
  return {
    id: 1,
    username: 'mkabila',
    first_name: 'Marie',
    last_name: 'Kabila',
    email: 'mkabila@arptc.example',
    groups: ['Gestion de carrière'],
    permissions: [],
    agent: null,
    recoit_alertes: true,
    resume_quotidien: true,
    inactivite: 30,
    ...extra,
  }
}

async function mountView(extra: Partial<authApi.User> = {}) {
  vi.mocked(authApi.login).mockResolvedValue(user(extra))
  await useAuthStore().login('mkabila', 'secret')
  const wrapper = mount(PreferencesView, { global: { plugins: [PrimeVue, ToastService] } })
  await flushPromises()
  return wrapper
}

function interrupteur(wrapper: Awaited<ReturnType<typeof mountView>>) {
  return wrapper.get('#resume-quotidien').element as HTMLInputElement
}

describe('PreferencesView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })

  it('shows the digest on by default, with the address', async () => {
    const wrapper = await mountView()
    expect(interrupteur(wrapper).checked).toBe(true)
    expect(wrapper.get('[data-test="preferences-adresse"]').text()).toContain(
      'mkabila@arptc.example',
    )
  })

  it('turns the digest off and keeps the answer', async () => {
    vi.mocked(authApi.updatePreferences).mockResolvedValue(user({ resume_quotidien: false }))
    const wrapper = await mountView()
    await wrapper.get('#resume-quotidien').setValue(false)
    await flushPromises()
    expect(authApi.updatePreferences).toHaveBeenCalledWith({ resume_quotidien: false })
    expect(useAuthStore().user?.resume_quotidien).toBe(false)
    expect(interrupteur(wrapper).checked).toBe(false)
  })

  it('says a digest needs an address', async () => {
    const wrapper = await mountView({ email: '' })
    expect(wrapper.find('[data-test="preferences-sans-adresse"]').exists()).toBe(true)
  })

  it('says when the profile receives no alert', async () => {
    const wrapper = await mountView({ recoit_alertes: false })
    expect(wrapper.find('[data-test="preferences-sans-alertes"]').exists()).toBe(true)
  })

  it('reports a failed save and keeps the old value', async () => {
    vi.mocked(authApi.updatePreferences).mockRejectedValue(new ApiError(500, 'non'))
    const wrapper = await mountView()
    await wrapper.get('#resume-quotidien').setValue(false)
    await flushPromises()
    expect(wrapper.find('[data-test="preferences-error"]').exists()).toBe(true)
    expect(useAuthStore().user?.resume_quotidien).toBe(true)
    expect(interrupteur(wrapper).checked).toBe(true)
  })
})
