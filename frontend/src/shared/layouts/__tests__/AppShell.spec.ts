import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as authApi from '@/features/auth/api/auth'
import * as alertesApi from '@/features/alertes/api/alertes'
import * as validationsApi from '@/features/validations/api/validations'
import { useAuthStore } from '@/features/auth/stores/auth'
import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

import AppShell from '../AppShell.vue'

vi.mock('@/features/auth/api/auth')
vi.mock('@/features/validations/api/validations')
vi.mock('@/features/alertes/api/alertes')

const page = { template: '<div data-test="page">page</div>' }

async function mountAs(permissions: string[], url = '/', compteur = 0, recoit = false) {
  vi.mocked(authApi.login).mockResolvedValue({
    id: 1,
    username: 'u',
    first_name: 'Test',
    last_name: 'User',
    email: '',
    groups: permissions.length ? ['Profil'] : [],
    permissions,
    agent: null,
    recoit_alertes: recoit,
    resume_quotidien: true,
    inactivite: 30,
  })
  vi.mocked(alertesApi.fetchCompte).mockResolvedValue({ nouvelles: 4 })
  vi.mocked(validationsApi.fetchCompteur).mockResolvedValue({ a_valider: compteur })
  await useAuthStore().login('u', 'p')

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: '/',
        component: AppShell,
        children: [
          { path: '', component: page },
          ...Object.entries(MODULE_PERMISSIONS).map(([key, permission]) => ({
            path: key,
            component: page,
            meta: { title: key, permission },
          })),
          { path: 'design', component: page, meta: { permission: MODULE_PERMISSIONS.systeme } },
        ],
      },
    ],
  })
  await router.push(url)
  const wrapper = mount({ template: '<RouterView />' }, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return { wrapper, router }
}

function menu(wrapper: Awaited<ReturnType<typeof mountAs>>['wrapper']) {
  return wrapper.findAll('nav a').map((link) => link.attributes('href'))
}

describe('AppShell', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })

  it('shows only the modules of the user', async () => {
    const { wrapper } = await mountAs([
      MODULE_PERMISSIONS.agents,
      MODULE_PERMISSIONS.paie,
      MODULE_PERMISSIONS.referentiels,
    ])

    expect(menu(wrapper)).toEqual([
      '/',
      '/agents',
      '/agents/pieces',
      '/agents/absences',
      '/agents/heures-sup',
      '/agents/conges',
      '/agents/retraites',
      '/stagiaires',
      '/journaliers',
      '/listes',
      '/validations',
      '/paie',
      '/referentiels',
    ])
    expect(wrapper.find('.group').exists()).toBe(true)
  })

  it('shows the sick and maternity leave of the month to its readers only', async () => {
    const { wrapper } = await mountAs([MODULE_PERMISSIONS.agents, 'agents.view_absences_paie'])
    expect(menu(wrapper)).toContain('/agents/absences-paie')
  })

  it('shows the technical pages to the system administrator', async () => {
    const { wrapper } = await mountAs([MODULE_PERMISSIONS.referentiels, MODULE_PERMISSIONS.systeme])

    expect(menu(wrapper)).toEqual(['/', '/referentiels', '/messagerie', '/systeme', '/design'])
  })

  it('shows the audit log to its readers only', async () => {
    const reader = await mountAs([MODULE_PERMISSIONS.agents, MODULE_PERMISSIONS.audit])
    expect(menu(reader.wrapper)).toEqual([
      '/',
      '/agents',
      '/agents/pieces',
      '/agents/absences',
      '/agents/heures-sup',
      '/agents/conges',
      '/agents/retraites',
      '/stagiaires',
      '/journaliers',
      '/listes',
      '/validations',
      '/audit',
    ])

    setActivePinia(createPinia())
    const other = await mountAs([MODULE_PERMISSIONS.agents, MODULE_PERMISSIONS.carriere])
    expect(menu(other.wrapper)).not.toContain('/audit')
  })

  it('hides the Administration heading when it would be empty', async () => {
    const { wrapper } = await mountAs([])

    expect(menu(wrapper)).toEqual(['/'])
    expect(wrapper.find('.group').exists()).toBe(false)
  })

  it('refuses a module without its permission, keeping the URL', async () => {
    const { wrapper, router } = await mountAs([MODULE_PERMISSIONS.agents], '/social')

    expect(wrapper.find('[data-test="access-denied"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="page"]').exists()).toBe(false)
    expect(router.currentRoute.value.path).toBe('/social')
    expect(wrapper.get('[data-test="access-denied"] a').attributes('href')).toBe('/')
  })

  it('opens a module with its permission', async () => {
    const { wrapper } = await mountAs([MODULE_PERMISSIONS.social], '/social')

    expect(wrapper.find('[data-test="page"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="access-denied"]').exists()).toBe(false)
  })
})

describe('AppShell top-bar search', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    setActivePinia(createPinia())
  })

  it('opens the agent list filtered on the text', async () => {
    const { wrapper, router } = await mountAs([MODULE_PERMISSIONS.agents])
    const input = wrapper.find('[data-test="topbar-search"]')
    await input.setValue('  mukendi ')
    await input.trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/agents')
    expect(router.currentRoute.value.query).toEqual({ q: 'mukendi' })
  })

  it('is hidden without the Agents module', async () => {
    const { wrapper } = await mountAs([MODULE_PERMISSIONS.referentiels])
    expect(wrapper.find('[data-test="topbar-search"]').exists()).toBe(false)
  })

  it('counts the operations to validate next to Validations', async () => {
    const { wrapper } = await mountAs([MODULE_PERMISSIONS.agents!], '/', 3)
    expect(validationsApi.fetchCompteur).toHaveBeenCalled()
    expect(wrapper.get('[data-test="menu-badge"]').text()).toBe('3')
  })

  it('shows no badge when nothing waits, and asks nothing without the Agents module', async () => {
    const { wrapper } = await mountAs([MODULE_PERMISSIONS.agents!])
    expect(wrapper.find('[data-test="menu-badge"]').exists()).toBe(false)
    vi.mocked(validationsApi.fetchCompteur).mockClear()
    setActivePinia(createPinia())
    await mountAs([MODULE_PERMISSIONS.paie!])
    expect(validationsApi.fetchCompteur).not.toHaveBeenCalled()
  })

  it('shows the bell with its count to the users who receive alerts', async () => {
    const { wrapper } = await mountAs([], '/', 0, true)
    expect(wrapper.find('[data-test="cloche-badge"]').text()).toBe('4')
  })

  it('shows no bell to the users who receive no alert', async () => {
    const { wrapper } = await mountAs([])
    expect(wrapper.find('[data-test="cloche"]').exists()).toBe(false)
    expect(alertesApi.fetchCompte).not.toHaveBeenCalled()
  })
})
