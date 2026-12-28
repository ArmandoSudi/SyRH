import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/rubriques'
import type { RubriquePaie } from '@/features/paie/api/rubriques'
import { localDate } from '@/shared/utils/dates'

import PaieView from '../../views/PaieView.vue'

vi.mock('@/features/paie/api/rubriques', async (original) => ({
  ...(await original<typeof api>()),
  fetchRubriques: vi.fn<typeof api.fetchRubriques>(),
}))
vi.mock('@/features/referentiels/api/edition')

const PERIODE = { date_ouverture: '2015-01-01', date_fermeture: null }
const SANS_BAREME = { genre_bareme: '' as const, bareme_en_vigueur: null }
const RUBRIQUES: RubriquePaie[] = [
  {
    id: 1, code: 'SAL-BASE', libelle: 'Salaire de base', libelle_en: 'Basic salary',
    nature: 'gain', mode_calcul: 'calcule', role: 'salaire_base', base: '',
    imposable: true, cotisable: true, ordre: 10, organisme: '', ...PERIODE, ...SANS_BAREME,
  },
  {
    id: 10, code: 'SYN', libelle: 'Cotisation syndicale', libelle_en: 'Union dues',
    nature: 'retenue', mode_calcul: 'taux_base', role: '', base: 'salaire_base',
    imposable: false, cotisable: false, ordre: 30, organisme: 'cnss', ...PERIODE, ...SANS_BAREME,
  },
  {
    id: 13, code: 'AVA', libelle: 'Avance sur salaire', libelle_en: 'Salary advance',
    nature: 'retenue', mode_calcul: 'montant_saisi', role: '', base: '',
    imposable: false, cotisable: false, ordre: 60, organisme: '', ...PERIODE, ...SANS_BAREME,
  },
] // prettier-ignore

// PrimeVue's tabs ask for it on a timer, which may fire after a test has removed its stubs.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function mountView() {
  const router = createRouter({ history: createMemoryHistory(), routes: [] })
  const wrapper = mount(PaieView, {
    global: { plugins: [PrimeVue, ToastService, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  await wrapper.get('[data-test="tab-rubriques"]').trigger('click')
  await flushPromises()
  return wrapper
}

function codes(wrapper: Awaited<ReturnType<typeof mountView>>) {
  return wrapper
    .findAll('[data-test="rubriques"] tbody tr')
    .map((tr) => tr.find('td').text())
    .filter(Boolean)
}

vi.mock('@/features/paie/components/PeriodesTable.vue', () => ({
  default: { template: '<div />' },
}))

describe('Paie › Rubriques', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(api.fetchRubriques).mockResolvedValue(RUBRIQUES)
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    // Nor ResizeObserver, which PrimeVue's tab list uses for its ink bar.
    vi.stubGlobal(
      'ResizeObserver',
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('lists the items open today with their labels, calculation and tags', async () => {
    signIn()
    const wrapper = await mountView()

    expect(api.fetchRubriques).toHaveBeenCalledWith({
      date: localDate(new Date()),
      nature: undefined,
    })
    expect(codes(wrapper)).toEqual(['SAL-BASE', 'SYN', 'AVA'])
    const table = wrapper.get('[data-test="rubriques"]').text()
    expect(table).toContain('Basic salary')
    const calculs = wrapper.findAll('[data-test="calcul"]').map((c) => c.text())
    expect(calculs).toEqual(['Calculé par SyRH', 'Taux × base', 'Montant saisi'])
    const precisions = wrapper.findAll('[data-test="precision"]').map((c) => c.text())
    expect(precisions).toEqual(['Salaire de base', 'Base : salaire de base'])
    const organismes = wrapper.findAll('[data-test="organisme"]').map((c) => c.text())
    expect(organismes).toEqual(['Déclarée à : CNSS'])
    expect(wrapper.findAll('[data-test="assiettes"]')[0]!.text()).toBe('ImposableCotisable')
    expect(wrapper.findAll('[data-test="assiettes"]')[1]!.text()).toBe('')
  })

  it('filters by text locally and by nature on the server', async () => {
    signIn()
    const wrapper = await mountView()

    await wrapper.get('[data-test="rubriques-search"]').setValue('advance')
    expect(codes(wrapper)).toEqual(['AVA'])
    await wrapper.get('[data-test="rubriques-search"]').setValue('cotisation')
    expect(codes(wrapper)).toEqual(['SYN'])
    await wrapper.get('[data-test="rubriques-search"]').setValue('prime')
    expect(wrapper.get('[data-test="rubriques"]').text()).toContain(
      'Aucune rubrique ne correspond à ces filtres.',
    )

    wrapper
      .get('[data-test="rubriques-nature"]')
      .findComponent({ name: 'Select' })
      .vm.$emit('update:modelValue', 'retenue')
    await flushPromises()
    expect(api.fetchRubriques).toHaveBeenLastCalledWith({
      date: localDate(new Date()),
      nature: 'retenue',
    })
  })

  it('says when the items cannot be loaded', async () => {
    signIn()
    vi.mocked(api.fetchRubriques).mockRejectedValue(new Error('HTTP 502'))
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="rubriques-error"]').text()).toContain('HTTP 502')
  })

  it('is read-only without the edit rights, such as for the Direction RH', async () => {
    signIn()
    const wrapper = await mountView()
    expect(wrapper.find('[data-test="rubriques-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="ligne-actions"]').exists()).toBe(false)
  })

  it('offers adding and the row actions to Rémunération', async () => {
    signIn('paie.view_rubriquepaie', 'paie.add_rubriquepaie', 'paie.change_rubriquepaie')
    const wrapper = await mountView()
    expect(wrapper.find('[data-test="rubriques-ajouter"]').exists()).toBe(true)

    await wrapper.findAll('[data-test="ligne-actions"]')[0]!.trigger('click')
    await flushPromises()
    const items = wrapper.findAll('[data-test="ligne-menu"] .p-menu-item').map((i) => i.text())
    expect(items).toEqual(['Corriger', 'Remplacer à une date', 'Fermer'])
  })
})
