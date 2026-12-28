import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as authApi from '@/features/auth/api/auth'
import { ApiError } from '@/shared/utils/http'

import LoginView from '../LoginView.vue'

vi.mock('@/features/auth/api/auth')

const marie: authApi.User = {
  id: 1,
  username: 'mkabila',
  first_name: 'Marie',
  last_name: 'Kabila',
  email: '',
  groups: [],
  permissions: [],
  agent: null,
  recoit_alertes: false,
  resume_quotidien: true,
  inactivite: 30,
}

async function mountLogin(url = '/connexion') {
  const page = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/connexion', component: LoginView },
      { path: '/', component: page },
      { path: '/agents', component: page },
    ],
  })
  await router.push(url)
  const wrapper = mount(LoginView, { global: { plugins: [router, PrimeVue] } })
  return { wrapper, router }
}

async function fillAndSubmit(wrapper: Awaited<ReturnType<typeof mountLogin>>['wrapper']) {
  await wrapper.get('#username').setValue('mkabila')
  await wrapper.get('#password').setValue('secret')
  await wrapper.get('form').trigger('submit')
}

describe('LoginView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })

  it('submits the credentials and goes to the dashboard', async () => {
    vi.mocked(authApi.login).mockResolvedValue(marie)
    const { wrapper, router } = await mountLogin()

    await fillAndSubmit(wrapper)
    await flushPromises()

    expect(authApi.login).toHaveBeenCalledWith('mkabila', 'secret')
    expect(router.currentRoute.value.path).toBe('/')
  })

  it('returns to the screen first asked for', async () => {
    vi.mocked(authApi.login).mockResolvedValue(marie)
    const { wrapper, router } = await mountLogin('/connexion?redirect=/agents')

    await fillAndSubmit(wrapper)
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/agents')
  })

  it('ignores a redirect to another site', async () => {
    vi.mocked(authApi.login).mockResolvedValue(marie)
    const { wrapper, router } = await mountLogin('/connexion?redirect=https://example.com')

    await fillAndSubmit(wrapper)
    await flushPromises()

    expect(router.currentRoute.value.fullPath).toBe('/')
  })

  it('shows the server message and empties the password on failure', async () => {
    vi.mocked(authApi.login).mockRejectedValue(
      new ApiError(400, 'Identifiant ou mot de passe incorrect.'),
    )
    const { wrapper, router } = await mountLogin()

    await fillAndSubmit(wrapper)
    await flushPromises()

    expect(wrapper.get('[data-test="error"]').text()).toBe('Identifiant ou mot de passe incorrect.')
    expect((wrapper.get('#username').element as HTMLInputElement).value).toBe('mkabila')
    expect((wrapper.get('#password').element as HTMLInputElement).value).toBe('')
    expect(router.currentRoute.value.path).toBe('/connexion')
  })

  it('shows a generic message when the server is unreachable', async () => {
    vi.mocked(authApi.login).mockRejectedValue(new TypeError('Failed to fetch'))
    const { wrapper } = await mountLogin()

    await fillAndSubmit(wrapper)
    await flushPromises()

    expect(wrapper.get('[data-test="error"]').text()).toContain('Connexion impossible')
  })

  it('disables the button while signing in', async () => {
    let finish: (user: authApi.User) => void = () => {}
    vi.mocked(authApi.login).mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const { wrapper } = await mountLogin()

    await fillAndSubmit(wrapper)

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
    await wrapper.get('form').trigger('submit')
    expect(authApi.login).toHaveBeenCalledTimes(1)

    finish(marie)
    await flushPromises()
  })

  it('keeps the button disabled until both fields are filled', async () => {
    const { wrapper } = await mountLogin()

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
  })

  it('sets up the phone, then asks for its code', async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      etape: 'activation',
      secret: 'JBSWY3DP',
      qr: { cote: 25, trace: 'M0 0h1v1h-1z' },
    })
    vi.mocked(authApi.loginCode)
      .mockRejectedValueOnce(new ApiError(400, 'Code incorrect', {}, {}))
      .mockResolvedValueOnce(marie)
    const { wrapper, router } = await mountLogin('/connexion?redirect=/agents')
    await fillAndSubmit(wrapper)
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/connexion')
    expect(wrapper.get('[data-test=secret]').text()).toBe('JBSWY3DP')
    expect(wrapper.find('[data-test=qr]').exists()).toBe(true)
    await wrapper.get('#code').setValue('123 456')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[data-test=error]').text()).toBe('Code incorrect')
    await wrapper.get('#code').setValue('654321')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(authApi.loginCode).toHaveBeenLastCalledWith('654321')
    expect(router.currentRoute.value.path).toBe('/agents')
  })

  it('goes back to the password when the step has ended', async () => {
    vi.mocked(authApi.login).mockResolvedValue({ etape: 'code' })
    vi.mocked(authApi.loginCode).mockRejectedValue(
      new ApiError(400, 'Le délai est dépassé.', {}, { etape: 'identifiants' }),
    )
    const { wrapper } = await mountLogin('/connexion?inactif')
    expect(wrapper.find('[data-test=inactif]').exists()).toBe(true)
    await fillAndSubmit(wrapper)
    await flushPromises()
    expect(wrapper.find('[data-test=inactif]').exists()).toBe(false)
    await wrapper.get('#code').setValue('654321')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[data-test=error]').text()).toBe('Le délai est dépassé.')
    expect(wrapper.find('#password').exists()).toBe(true)
  })
})
