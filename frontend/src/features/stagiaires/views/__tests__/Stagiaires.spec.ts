import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import type { Component } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as referentiels from '@/features/referentiels/api/referentiels'
import type { Changement, DocumentPersonne } from '@/features/registres/api/registres'
import * as api from '@/features/stagiaires/api/stagiaires'
import StagiaireDialog from '@/features/stagiaires/components/StagiaireDialog.vue'
import * as validations from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import AttestationView from '../AttestationView.vue'
import PrimesView from '../PrimesView.vue'
import StagiairesView from '../StagiairesView.vue'
import StagiaireView from '../StagiaireView.vue'
import { stage, stagiaire } from './donnees'

vi.mock('@/features/stagiaires/api/stagiaires', async (original) => ({
  ...(await original<typeof api>()),
  fetchStages: vi.fn<typeof api.fetchStages>(),
  fetchStagiaire: vi.fn<typeof api.fetchStagiaire>(),
  fetchDoublons: vi.fn<typeof api.fetchDoublons>(),
  fetchEtablissements: vi.fn<typeof api.fetchEtablissements>(),
  ajouterStagiaire: vi.fn<typeof api.ajouterStagiaire>(),
  corrigerStagiaire: vi.fn<typeof api.corrigerStagiaire>(),
  corrigerStage: vi.fn<typeof api.corrigerStage>(),
  changerFin: vi.fn<typeof api.changerFin>(),
  fetchPrimes: vi.fn<typeof api.fetchPrimes>(),
  etablirAttestation: vi.fn<typeof api.etablirAttestation>(),
  annulerStage: vi.fn<typeof api.annulerStage>(),
  retirerDocument: vi.fn<typeof api.retirerDocument>(),
}))
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/features/validations/api/validations')

const ECRIT = [
  'stagiaires.add_stagiaire',
  'stagiaires.change_stagiaire',
  'stagiaires.add_stage',
  'stagiaires.change_stage',
  'stagiaires.add_documentstagiaire',
  'stagiaires.change_documentstagiaire',
]

async function monter(vue: Component, permissions = ECRIT, path = '/stagiaires/3', props = {}) {
  const auth = useAuthStore()
  auth.user = { id: 1, permissions, groups: [] } as unknown as typeof auth.user
  const vide = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/stagiaires', name: 'stagiaires', component: vide },
      { path: '/stagiaires/:id', name: 'stagiaires-fiche', component: vide },
      {
        path: '/stagiaires/:id/stages/:stage/attestation',
        name: 'stagiaires-attestation',
        component: vide,
      },
      { path: '/stagiaires/primes', name: 'stagiaires-primes', component: vide },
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
  vi.mocked(referentiels.fetchTypesStage).mockResolvedValue([])
  vi.mocked(validations.fetchCompteur).mockResolvedValue({ a_valider: 0 })
  vi.mocked(api.fetchEtablissements).mockResolvedValue([])
  vi.mocked(api.fetchDoublons).mockResolvedValue([])
  vi.mocked(api.fetchStagiaire).mockResolvedValue(stagiaire())
  vi.mocked(api.fetchStages).mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [stage({ fin: '2027-01-15' })],
  })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('StagiairesView', () => {
  it('lists the internships with their actual last day, linked to the intern', async () => {
    const { wrapper } = await monter(StagiairesView, [], '/stagiaires')
    const texte = wrapper.get('[data-test="stages"]').text()
    expect(texte).toContain('au 15/01/2027')
    expect(texte).toContain('Encadreur : Ilunga')
    expect(wrapper.get('[data-test="stages-stagiaire"]').attributes('href')).toBe('/stagiaires/3')
    expect(wrapper.get('[data-test="stages-compte"]').text()).toBe('1 stage')
    expect(wrapper.find('[data-test="stages-ajouter"]').exists()).toBe(false)
  })

  it('filters by name and school, then clears', async () => {
    vi.useFakeTimers()
    const { wrapper } = await monter(StagiairesView, ECRIT, '/stagiaires')
    await wrapper.get('[data-test="stages-q"]').setValue(' kalala ')
    await wrapper.get('[data-test="stages-etablissement"]').setValue('kinshasa')
    await vi.advanceTimersByTimeAsync(300)
    expect(api.fetchStages).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'kalala', etablissement: 'kinshasa', page: 1 }),
    )
    await wrapper.get('[data-test="stages-effacer"]').trigger('click')
    await flushPromises()
    expect(api.fetchStages).toHaveBeenLastCalledWith({ page: 1, taille: 25 })
  })
})

describe('StagiaireDialog', () => {
  it('shows an intern already registered, and opens the new one', async () => {
    vi.useFakeTimers()
    vi.mocked(api.fetchDoublons).mockResolvedValue([
      { id: 8, nom: 'Kalala', date_naissance: '2002-05-04', lieu_naissance: 'Kananga', stages: 1 },
    ])
    const { wrapper } = await monter(StagiaireDialog, ECRIT, '/stagiaires', {
      visible: true,
      mode: 'nouveau',
    })
    await wrapper.get('[data-test="s-nom"]').setValue('Kalala')
    wrapper
      .findAllComponents({ name: 'DatePicker' })[0]!
      .vm.$emit('update:modelValue', new Date(2002, 4, 4))
    await vi.advanceTimersByTimeAsync(300)
    expect(api.fetchDoublons).toHaveBeenCalledWith('Kalala', '2002-05-04')
    const lien = wrapper.get('[data-test="stagiaire-doublons"] a')
    expect(lien.attributes('href')).toBe('/stagiaires/8')
    expect(lien.text()).toContain('04/05/2002 à Kananga')
  })

  it('shows the refusals of both parts on their fields', async () => {
    vi.mocked(api.ajouterStagiaire).mockRejectedValue(
      new ApiError(400, 'x', { nom: ['Obligatoire.'], encadreur: ["N'est pas en service."] }),
    )
    const { wrapper } = await monter(StagiaireDialog, ECRIT, '/stagiaires', {
      visible: true,
      mode: 'nouveau',
    })
    await wrapper.get('[data-test="stagiaire-soumettre"]').trigger('click')
    await flushPromises()
    expect(vi.mocked(api.ajouterStagiaire).mock.calls[0]![1]).toMatchObject({
      soumettre: true,
      prime: null,
      encadreur: null,
    })
    expect(wrapper.findAll('.error').map((e) => e.text())).toEqual([
      'Obligatoire.',
      "N'est pas en service.",
    ])
  })

  it('sends only the phone and email once the identity is fixed, but for the chef', async () => {
    vi.mocked(api.corrigerStagiaire).mockResolvedValue(stagiaire())
    const props = { visible: true, mode: 'identite', stagiaire: stagiaire({ telephone: '08' }) }
    const agent = (await monter(StagiaireDialog, ECRIT, '/stagiaires', props)).wrapper
    expect(agent.find('[data-test="identite-fixe"]').exists()).toBe(true)
    await agent.get('[data-test="stagiaire-enregistrer"]').trigger('click')
    expect(api.corrigerStagiaire).toHaveBeenLastCalledWith(3, { telephone: '08', courriel: '' })

    const droits = [...ECRIT, 'stagiaires.corriger_identite']
    const chef = (await monter(StagiaireDialog, droits, '/stagiaires', props)).wrapper
    expect(chef.find('[data-test="identite-fixe"]').exists()).toBe(false)
    await chef.get('[data-test="stagiaire-enregistrer"]').trigger('click')
    expect(api.corrigerStagiaire).toHaveBeenLastCalledWith(
      3,
      expect.objectContaining({ nom: 'Kalala', date_naissance: '2002-05-04' }),
    )
  })
})

describe('StagiaireView', () => {
  const operation = (statut: validations.StatutOperation, extra = {}) => ({
    id: 60,
    type_operation: 'changement_stage',
    statut,
    statut_libelle: statut,
    auteur: 1,
    dernier_motif: null,
    ...extra,
  })
  const changement = (statut: validations.StatutOperation): Changement => ({
    id: 6,
    date_fin: '2027-01-15',
    motif: 'Mémoire à finir',
    auteur_nom: 'Personnel',
    date_creation: '2026-12-01T10:00:00Z',
    operation: operation(statut),
  })

  it('shows a reader neither amounts, contact, documents nor actions', async () => {
    const { wrapper } = await monter(StagiaireView, [])
    expect(wrapper.get('[data-test="stagiaire-nom"]').text()).toBe('Kalala Grâce')
    expect(wrapper.get('[data-test="stagiaire-identite"]').text()).not.toContain('Téléphone')
    expect(wrapper.find('[data-test="stage-prime"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="stagiaire-documents"]').exists()).toBe(false)
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('extends a validated internship and cancels one with a reason', async () => {
    vi.mocked(api.fetchStagiaire).mockResolvedValue(
      stagiaire({ stages: [stage({ prime: '150.50' })], telephone: '', courriel: '' }),
    )
    vi.mocked(api.changerFin).mockResolvedValue(
      stagiaire({ stages: [stage({ changements: [changement('soumise')] })] }),
    )
    const { wrapper } = await monter(StagiaireView)
    expect(wrapper.get('[data-test="stage-prime"]').text()).toContain('150,50 USD')
    expect(wrapper.find('[data-test="stage-annuler"]').exists()).toBe(true)
    await wrapper.get('[data-test="stage-finir"]').trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="fin-motif"]').setValue('Mémoire')
    await wrapper.get('[data-test="fin-soumettre"]').trigger('click')
    await flushPromises()
    expect(vi.mocked(api.changerFin).mock.calls[0]!.slice(1)).toEqual([
      { date_fin: '2026-12-31', motif: 'Mémoire' },
      null,
    ])
    // A change waits: neither another one nor a cancellation.
    expect(wrapper.get('[data-test="changement"]').text()).toContain('15/01/2027')
    expect(wrapper.find('[data-test="stage-finir"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="stage-annuler"]').exists()).toBe(false)
  })

  it('offers to correct the last rejected change to its author', async () => {
    vi.mocked(api.fetchStagiaire).mockResolvedValue(
      stagiaire({ stages: [stage({ changements: [changement('rejetee')] })] }),
    )
    const { wrapper } = await monter(StagiaireView)
    expect(wrapper.find('[data-test="changement-corriger"]').exists()).toBe(true)
  })

  it('submits a draft, and says why it cannot be', async () => {
    const brouillon = stage({ statut: 'brouillon', operation: operation('brouillon') })
    vi.mocked(api.fetchStagiaire).mockResolvedValue(stagiaire({ stages: [brouillon] }))
    const { wrapper } = await monter(StagiaireView)
    expect(wrapper.find('[data-test="stage-finir"]').exists()).toBe(false)
    await wrapper.get('[data-test="stage-soumettre"]').trigger('click')
    expect(validations.soumettre).toHaveBeenCalledWith(60)
  })

  it('closes the internships of an intern hired since, and links the agent', async () => {
    vi.mocked(api.fetchStagiaire).mockResolvedValue(
      stagiaire({ agent: { id: 9, matricule: 'AR/0009/26' } }),
    )
    const { wrapper } = await monter(StagiaireView)
    expect(wrapper.get('[data-test="stagiaire-agent"] a').attributes('href')).toBe('/agents/9')
    expect(wrapper.find('[data-test="stage-ajouter"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="stage-finir"]').exists()).toBe(false)
  })

  it('issues the certificate from the last day, then neither changes nor cancels', async () => {
    const fini = { fin: '2026-01-31', statut: 'termine' as const }
    vi.mocked(api.fetchStagiaire).mockResolvedValue(stagiaire({ stages: [stage(fini)] }))
    vi.mocked(api.etablirAttestation).mockResolvedValue(stagiaire())
    const { wrapper, router } = await monter(StagiaireView)
    await wrapper.get('[data-test="stage-attester"]').trigger('click')
    await flushPromises()
    expect(api.etablirAttestation).toHaveBeenCalled()
    expect(router.currentRoute.value.path).toBe('/stagiaires/3/stages/5/attestation')

    vi.mocked(api.fetchStagiaire).mockResolvedValue(
      stagiaire({
        stages: [stage({ ...fini, numero_attestation: 'ATS/2026/0001', date_attestation: '2026-02-01' })], // prettier-ignore
      }),
    )
    const apres = (await monter(StagiaireView)).wrapper
    expect(apres.get('[data-test="stage-attestation"]').text()).toContain('ATS/2026/0001')
    for (const action of ['attester', 'finir', 'annuler']) {
      expect(apres.find(`[data-test="stage-${action}"]`).exists()).toBe(false)
    }
  })

  it('offers « Engager » to those who hire, once nothing waits', async () => {
    const droit = ['agents.add_agent']
    const lien = (await monter(StagiaireView, droit)).wrapper.get('[data-test="stagiaire-engager"]')
    expect(lien.attributes('href')).toBe('/agents/nouveau?stagiaire=3')
    for (const changes of [
      { agent: { id: 9, matricule: 'AR/0009/26' } },
      { stages: [stage({ changements: [changement('soumise')] })] },
      { stages: [stage({ statut: 'soumis' })] },
    ]) {
      vi.mocked(api.fetchStagiaire).mockResolvedValue(stagiaire(changes))
      const { wrapper } = await monter(StagiaireView, droit)
      expect(wrapper.find('[data-test="stagiaire-engager"]').exists()).toBe(false)
    }
  })

  it('withdraws a document with a reason', async () => {
    const document: DocumentPersonne = {
      id: 4, titre: 'Convention', nom_original: 'c.pdf', type_mime: 'application/pdf',
      taille: 900, date_creation: '2026-12-01T10:00:00Z', cree_par_nom: 'Personnel',
      retire: false, motif_retrait: '', date_retrait: null, retire_par_nom: null,
    } // prettier-ignore
    vi.mocked(api.fetchStagiaire).mockResolvedValue(stagiaire({ documents: [document] }))
    vi.mocked(api.retirerDocument).mockResolvedValue(
      stagiaire({ documents: [{ ...document, retire: true, motif_retrait: 'Autre stagiaire' }] }),
    )
    const { wrapper } = await monter(StagiaireView)
    const ligne = wrapper.get('[data-test="document"]')
    expect(ligne.get('a').attributes('href')).toBe('/api/stagiaires/3/documents/4/fichier/')
    await ligne.get('[data-test="document-retirer"]').trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="motif"]').setValue('Autre stagiaire')
    await wrapper.get('[data-test="motif-confirmer"]').trigger('click')
    await flushPromises()
    expect(api.retirerDocument).toHaveBeenCalledWith(3, 4, 'Autre stagiaire')
    expect(wrapper.get('[data-test="document"]').text()).toContain('« Autre stagiaire »')
  })
})

describe('AttestationView', () => {
  const PATH = '/stagiaires/3/stages/5/attestation'

  it('prints the actual dates and the number, without the allowance', async () => {
    vi.mocked(api.fetchStagiaire).mockResolvedValue(
      stagiaire({
        stages: [
          stage({
            fin: '2027-01-15',
            prime: '150.50',
            numero_attestation: 'ATS/2027/0001',
            date_attestation: '2027-01-18',
          }),
        ],
      }),
    )
    const texte = (await monter(AttestationView, [], PATH)).wrapper
      .get('[data-test="attestation"]')
      .text()
    expect(texte).toContain('N° ATS/2027/0001')
    expect(texte).toContain('Madame Kalala Grâce, née à Kananga le 04/05/2002')
    expect(texte).toContain('du 02/11/2026 au 15/01/2027.')
    expect(texte).toContain('Fait à Kinshasa, le 18/01/2027')
    expect(texte).not.toContain('150')
  })

  it('has nothing to print before the issue', async () => {
    const { wrapper } = await monter(AttestationView, [], PATH)
    expect(wrapper.find('[data-test="attestation-absente"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="attestation-imprimer"]').exists()).toBe(false)
  })
})

describe('PrimesView', () => {
  it('lists the month with its total, and changes month', async () => {
    vi.mocked(api.fetchPrimes).mockImplementation(async (mois) => ({
      mois: mois ?? '2026-01', debut: '2026-01-01', fin: '2026-01-31', jours: 31, total: '70.97',
      lignes: [{
        stage: 5, stagiaire: 3, stagiaire_nom: 'Kalala Grâce', type_nom: 'Stage académique',
        unite_nom: 'Service juridique', du: '2026-01-10', au: '2026-01-31', jours: 22,
        prime: '100.00', montant: '70.97',
      }],
    })) // prettier-ignore
    const { wrapper } = await monter(PrimesView, [], '/stagiaires/primes')
    expect(wrapper.get('[data-test="primes"]').text()).toMatch(/70,97\sUSD/)
    expect(wrapper.get('[data-test="primes-total"]').text()).toMatch(/Total : 70,97\sUSD/)
    await wrapper.get('[data-test="primes-suivant"]').trigger('click')
    await flushPromises()
    expect(api.fetchPrimes).toHaveBeenLastCalledWith('2026-02')
    expect(wrapper.get('[data-test="primes-export"]').attributes('href')).toBe(
      '/api/stagiaires/primes/export/?mois=2026-02',
    )
  })
})
