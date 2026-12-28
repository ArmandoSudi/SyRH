import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Component } from 'vue'

import type { AgentResume } from '@/features/agents/api/agents'
import * as api from '@/features/agents/api/heuresSup'
import type { HeuresSup } from '@/features/agents/api/heuresSup'
import HeuresSupCard from '@/features/agents/components/HeuresSupCard.vue'
import HeuresSupDialog from '@/features/agents/components/HeuresSupDialog.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as referentiels from '@/features/referentiels/api/referentiels'
import * as validations from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import HeuresSupView from '../HeuresSupView.vue'

vi.mock('@/features/agents/api/heuresSup', async (original) => ({
  ...(await original<typeof api>()),
  fetchHeures: vi.fn<typeof api.fetchHeures>(),
  fetchHeuresAgent: vi.fn<typeof api.fetchHeuresAgent>(),
  fetchApercuHeures: vi.fn<typeof api.fetchApercuHeures>(),
  saisirHeures: vi.fn<typeof api.saisirHeures>(),
  corrigerHeures: vi.fn<typeof api.corrigerHeures>(),
  annulerHeures: vi.fn<typeof api.annulerHeures>(),
}))
vi.mock('@/features/agents/api/agents')
vi.mock('@/features/agents/api/documents')
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/features/validations/api/validations')

const AGENT: AgentResume = {
  id: 12,
  matricule: 'ARPTC/0012',
  nom: 'Mukendi',
  postnom: 'Ilunga',
  prenom: 'Paul',
}

function heures(id: number, extra: Partial<HeuresSup> = {}): HeuresSup {
  const statut = extra.statut ?? 'validee'
  return {
    id,
    agent: 12,
    matricule: 'ARPTC/0012',
    agent_nom: 'Mukendi Ilunga Paul',
    unite_nom: 'Bureau Carrière',
    date: '2025-03-15',
    heure_debut: '18:00',
    heure_fin: '02:00',
    lendemain: true,
    minutes: 480,
    tranches: { jour: 60, nuit: 300, repos: 120, ferie: 0 },
    travail: 'Inventaire',
    date_autorisation: '2025-03-14',
    autorise_par: 'Chef de service',
    document: { id: 5, nom: 'autorisation.pdf', retire: false },
    statut,
    statut_libelle: statut,
    date_annulation: null,
    motif_annulation: '',
    annule_par_nom: null,
    operation: {
      id: 30 + id,
      type_operation: 'heures_sup',
      statut: statut === 'annulee' ? 'validee' : statut,
      statut_libelle: statut,
      auteur: 1,
      dernier_motif: statut === 'rejetee' ? 'Heures à revoir' : null,
    },
    ...extra,
  }
}

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: permissions.length ? 1 : 99,
    username: 'u',
    first_name: '',
    last_name: '',
    email: '',
    groups: [],
    permissions: ['accounts.access_agents', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function monter(component: Component, props: Record<string, unknown> = {}) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/agents/:id(\\d+)', name: 'agents-fiche', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  const wrapper = mount(component, {
    props,
    global: { plugins: [PrimeVue, ToastService, router], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  signIn()
  vi.stubGlobal(
    'matchMedia',
    vi.fn<() => Partial<MediaQueryList>>(() => ({
      matches: false,
      addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
      removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
    })),
  )
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
  vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  vi.mocked(validations.fetchCompteur).mockResolvedValue({ a_valider: 0 })
})
afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('formats', () => {
  it('writes minutes as hours, signed', () => {
    expect([0, 60, 75, -75].map(api.formatMinutes)).toEqual([
      '0\u00a0h',
      '1\u00a0h',
      '1\u00a0h\u00a015',
      '−1\u00a0h\u00a015',
    ])
  })
})

describe('HeuresSupView', () => {
  beforeEach(() => {
    vi.mocked(api.fetchHeures).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [heures(1)],
    })
  })

  it('lists the entries with their bands and links to the fiche', async () => {
    const wrapper = await monter(HeuresSupView)
    const text = wrapper.get('[data-test="heures"]').text()
    expect(text).toContain('18:00 → 02:00 (lendemain)')
    expect(text).toContain('Jour ouvrable 1\u00a0h · Nuit 5\u00a0h · Repos hebdomadaire 2\u00a0h')
    expect(wrapper.get('[data-test="heures-agent"]').attributes('href')).toBe(
      '/agents/12#heures-sup',
    )
    expect(wrapper.find('[data-test="heures-ajouter"]').exists()).toBe(false)
  })

  it('filters by month and offers the entry to those who may add', async () => {
    signIn('agents.add_heuressup')
    const wrapper = await monter(HeuresSupView)
    expect(wrapper.find('[data-test="heures-ajouter"]').exists()).toBe(true)
    await wrapper
      .findComponent({ name: 'DatePicker' })
      .vm.$emit('update:modelValue', new Date(2025, 2, 1))
    await flushPromises()
    expect(api.fetchHeures).toHaveBeenLastCalledWith({ page: 1, mois: '2025-03', taille: 25 })
  })
})

describe('HeuresSupDialog', () => {
  const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

  async function remplir(wrapper: Awaited<ReturnType<typeof monter>>) {
    const [date] = wrapper.findAllComponents({ name: 'DatePicker' })
    const [debut, fin] = wrapper.findAllComponents({ name: 'Select' })
    await date!.vm.$emit('update:modelValue', new Date(2025, 2, 15))
    await debut!.vm.$emit('update:modelValue', '18:00')
    await fin!.vm.$emit('update:modelValue', '02:00')
    await flushPromises()
  }

  it('shows the split, warns on the ceiling, and names a refused agent', async () => {
    vi.mocked(api.fetchApercuHeures).mockResolvedValue({
      minutes: 480,
      lendemain: true,
      tranches: { jour: 60, nuit: 300, repos: 120, ferie: 0 },
      au_dela: [{ agent: 12, nom: 'Mukendi', motif: 'Au-delà du plafond mensuel : 8 h sur 5 h.' }],
    })
    const wrapper = await monter(HeuresSupDialog, { visible: true, agents: [AGENT] })
    await remplir(wrapper)
    expect(api.fetchApercuHeures).toHaveBeenLastCalledWith({
      date: '2025-03-15',
      heure_debut: '18:00',
      heure_fin: '02:00',
      agents: [12],
      heures: null,
    })
    expect(el('heures-apercu').textContent).toContain('Nuit 5\u00a0h')
    expect(el('heures-au-dela').textContent).toContain('8 h sur 5 h')

    vi.mocked(api.saisirHeures).mockRejectedValueOnce(
      new ApiError(400, 'Refusé', {}, { agents: [{ agent: 12, nom: 'Mukendi', erreurs: ['Absent.'] }] }), // prettier-ignore
    )
    el('heures-enregistrer').click()
    await flushPromises()
    expect(el('heures-refus').textContent).toContain('Mukendi : Absent.')
    expect(wrapper.emitted('enregistre')).toBeUndefined()

    vi.mocked(api.saisirHeures).mockResolvedValueOnce({ heures: 1 })
    el('heures-enregistrer').click()
    await flushPromises()
    expect(vi.mocked(api.saisirHeures).mock.lastCall![0]).toEqual([12])
    expect(wrapper.emitted('enregistre')).toEqual([[1]])
  })

  it('asks for an agent, and shows field errors', async () => {
    const wrapper = await monter(HeuresSupDialog, { visible: true })
    el('heures-enregistrer').click()
    await flushPromises()
    expect(api.saisirHeures).not.toHaveBeenCalled()
    expect(document.body.textContent).toContain('Choisissez au moins un agent.')
    wrapper.unmount()

    vi.mocked(api.saisirHeures).mockRejectedValue(
      new ApiError(400, 'Refusé', { fichier: ["Joignez l'autorisation signée."] }, {}),
    )
    await monter(HeuresSupDialog, { visible: true, agents: [AGENT] })
    el('heures-enregistrer').click()
    await flushPromises()
    expect(document.body.textContent).toContain("Joignez l'autorisation signée.")
  })
})

describe('HeuresSupCard', () => {
  beforeEach(() => {
    vi.mocked(api.fetchHeuresAgent).mockResolvedValue({
      mois: '2025-03',
      validees: 480,
      en_attente: 90,
      plafond: 40,
      heures: [heures(1, { statut: 'rejetee' }), heures(2), heures(3, { statut: 'annulee' })],
    })
  })

  it("shows the month's total and the entries, read only for readers", async () => {
    const wrapper = await monter(HeuresSupCard, { agent: AGENT })
    expect(wrapper.get('[data-test="heures-total"]').text()).toContain(
      '8\u00a0h validées · 1\u00a0h\u00a030 en attente · plafond 40\u00a0h',
    )
    expect(wrapper.get('[data-test="heures-rejet"]').text()).toContain('Heures à revoir')
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('corrects and submits a rejected entry, cancels a validated one with a reason', async () => {
    signIn('agents.add_heuressup', 'agents.change_heuressup')
    const wrapper = await monter(HeuresSupCard, { agent: AGENT })
    const [rejetee, validee, annulee] = wrapper.findAll('[data-test="heures-ligne"]')
    expect(rejetee!.find('[data-test="heures-corriger"]').exists()).toBe(true)
    expect(validee!.find('[data-test="heures-corriger"]').exists()).toBe(false)
    expect(annulee!.findAll('button')).toHaveLength(0)
    await rejetee!.get('[data-test="heures-soumettre"]').trigger('click')
    await flushPromises()
    expect(validations.soumettre).toHaveBeenCalledWith(31)

    await wrapper.findAll('[data-test="heures-annuler"]')[0]!.trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="heures-motif-annulation"]').setValue('Non fait')
    await wrapper.get('[data-test="heures-annuler-confirmer"]').trigger('click')
    await flushPromises()
    expect(api.annulerHeures).toHaveBeenCalledWith(12, 2, 'Non fait')
  })
})
