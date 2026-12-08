import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/journaliers/api/journaliers'
import JournalierDialog from '@/features/journaliers/components/JournalierDialog.vue'
import * as referentiels from '@/features/referentiels/api/referentiels'
import * as validations from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import JournaliersView from '../JournaliersView.vue'
import JournalierView from '../JournalierView.vue'
import { engagement, journalier } from './donnees'

vi.mock('@/features/journaliers/api/journaliers')
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/features/validations/api/validations')

const ECRIT = [
  'journaliers.add_journalier',
  'journaliers.change_journalier',
  'journaliers.add_engagement',
  'journaliers.change_engagement',
  'journaliers.view_montants',
]

async function monter(vue: Component, permissions = ECRIT, path = '/journaliers/3', props = {}) {
  const auth = useAuthStore()
  auth.user = { id: 1, permissions, groups: [] } as unknown as typeof auth.user
  const vide = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/journaliers', name: 'journaliers', component: vide },
      { path: '/journaliers/:id', name: 'journaliers-fiche', component: vide },
      { path: '/agents/nouveau', name: 'agents-nouveau', component: vide },
      { path: '/agents/:id', name: 'agents-fiche', component: vide },
    ],
  })
  await router.push(path)
  const wrapper = mount(vue, {
    props,
    global: { plugins: [PrimeVue, ToastService, router], stubs: { teleport: true } },
  })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
  vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  vi.mocked(validations.fetchCompteur).mockResolvedValue({ a_valider: 0 })
  vi.mocked(api.fetchTaches).mockResolvedValue([])
  vi.mocked(api.fetchDoublons).mockResolvedValue([])
  vi.mocked(api.fetchJournalier).mockResolvedValue(journalier())
  vi.mocked(api.fetchEngagements).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [engagement({ fin: '2027-01-15', taux: '7.50' })],
  })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('JournaliersView', () => {
  it('lists the engagements with their rate, for its readers only', async () => {
    const { wrapper } = await monter(JournaliersView, ECRIT, '/journaliers')
    const texte = wrapper.get('[data-test="journaliers"]').text()
    expect(texte).toContain('au 15/01/2027')
    expect(texte).toMatch(/7,50\sUSD/)
    expect(wrapper.get('[data-test="journaliers-nom"]').attributes('href')).toBe('/journaliers/3')

    const lecteur = (await monter(JournaliersView, [], '/journaliers')).wrapper
    expect(lecteur.get('[data-test="journaliers"]').text()).not.toContain('USD')
    expect(lecteur.find('[data-test="journaliers-ajouter"]').exists()).toBe(false)
  })

  it('filters by name and task, then clears', async () => {
    vi.useFakeTimers()
    const { wrapper } = await monter(JournaliersView, ECRIT, '/journaliers')
    await wrapper.get('[data-test="journaliers-q"]').setValue(' mabiala ')
    await wrapper.get('[data-test="journaliers-tache"]').setValue('jardin')
    await vi.advanceTimersByTimeAsync(300)
    expect(api.fetchEngagements).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'mabiala', tache: 'jardin', page: 1 }),
    )
    await wrapper.get('[data-test="journaliers-effacer"]').trigger('click')
    await flushPromises()
    expect(api.fetchEngagements).toHaveBeenLastCalledWith({ page: 1, taille: 25 })
  })
})

describe('JournalierDialog', () => {
  const props = { visible: true, mode: 'nouveau' }

  it('shows a day labourer already registered', async () => {
    vi.useFakeTimers()
    vi.mocked(api.fetchDoublons).mockResolvedValue([
      { id: 8, nom: 'Mabiala', date_naissance: '1990-03-02', lieu_naissance: 'Boma' },
    ])
    const { wrapper } = await monter(JournalierDialog, ECRIT, '/journaliers', props)
    await wrapper.get('[data-test="s-nom"]').setValue('Mabiala')
    wrapper
      .findAllComponents({ name: 'DatePicker' })[0]!
      .vm.$emit('update:modelValue', new Date(1990, 2, 2))
    await vi.advanceTimersByTimeAsync(300)
    expect(api.fetchDoublons).toHaveBeenCalledWith('Mabiala', '1990-03-02')
    expect(wrapper.get('[data-test="journalier-doublons"] a').attributes('href')).toBe(
      '/journaliers/8',
    )
  })

  it('sends both parts and shows their refusals on their fields', async () => {
    vi.mocked(api.ajouterJournalier).mockRejectedValue(
      new ApiError(400, 'x', { nom: ['Obligatoire.'], taux: ['Positif.'] }),
    )
    const { wrapper } = await monter(JournalierDialog, ECRIT, '/journaliers', props)
    wrapper.getComponent({ name: 'InputNumber' }).vm.$emit('update:modelValue', 7.5)
    await wrapper.get('[data-test="journalier-soumettre"]').trigger('click')
    await flushPromises()
    expect(vi.mocked(api.ajouterJournalier).mock.calls[0]![1]).toMatchObject({
      soumettre: true,
      taux: '7.50',
      unite: null,
    })
    expect(wrapper.findAll('.error').map((e) => e.text())).toEqual(['Obligatoire.', 'Positif.'])
  })
})

describe('JournalierView', () => {
  it('shows a reader neither rate, contact, documents nor actions', async () => {
    const { wrapper } = await monter(JournalierView, [])
    expect(wrapper.get('[data-test="journalier-nom"]').text()).toBe('Mabiala Joël')
    expect(wrapper.get('[data-test="journalier-identite"]').text()).not.toContain('Téléphone')
    expect(wrapper.find('[data-test="engagement-taux"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="journalier-documents"]').exists()).toBe(false)
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('submits a new last day, then waits for its validation', async () => {
    const operation = {
      id: 60,
      type_operation: 'changement_journalier',
      statut: 'soumise' as const,
      statut_libelle: 'Soumise',
      auteur: 1,
      dernier_motif: null,
    }
    vi.mocked(api.changerFin).mockResolvedValue(
      journalier({
        engagements: [
          engagement({
            changements: [
              {
                id: 6,
                date_fin: '2027-01-15',
                motif: 'Travaux à finir',
                auteur_nom: 'Personnel',
                date_creation: '2026-12-01T10:00:00Z',
                operation,
              },
            ],
          }),
        ],
      }),
    )
    const { wrapper } = await monter(JournalierView)
    await wrapper.get('[data-test="engagement-finir"]').trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="fin-motif"]').setValue('Travaux à finir')
    await wrapper.get('[data-test="fin-soumettre"]').trigger('click')
    await flushPromises()
    expect(vi.mocked(api.changerFin).mock.calls[0]!.slice(1)).toEqual([
      { date_fin: '2026-12-31', motif: 'Travaux à finir' },
      null,
    ])
    expect(wrapper.get('[data-test="changement"]').text()).toContain('15/01/2027')
    expect(wrapper.find('[data-test="engagement-finir"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="engagement-annuler"]').exists()).toBe(false)
  })
})
