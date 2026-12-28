import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/validations/api/validations'
import {
  formatAttente,
  messagesErreur,
  modifiable,
} from '@/features/validations/components/statuts'
import { ApiError } from '@/shared/utils/http'

import ValidationsView from '../views/ValidationsView.vue'
import ReglesApprobation from '../components/ReglesApprobation.vue'

vi.mock('@/features/validations/api/validations')

// PrimeVue's tabs ask for it on a timer, which may fire after a test has removed its stubs.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

function operation(overrides: Partial<api.Operation> = {}): api.Operation {
  return {
    id: 1,
    type_operation: 'mutation',
    type_libelle: 'Mutation ou changement de fonction',
    statut: 'soumise',
    statut_libelle: 'Soumise',
    agent: { id: 7, matricule: 'AR/0007/26', nom: 'Mukendi Patrick' },
    mois: null,
    stagiaire: null,
    journalier: null,
    auteur: { id: 2, nom: 'Kabongo Élodie' },
    etape: 'validation',
    unite: { id: 3, code: 'BCAR', nom: 'Bureau carrières' },
    approbation_requise: false,
    motif_approbation: '',
    date_creation: '2026-11-20T09:00:00Z',
    date_soumission: '2026-11-25T09:00:00Z',
    jours_attente: 2,
    dernier_motif: null,
    problemes: [],
    peut_decider: true,
    peut_soumettre: false,
    ...overrides,
  }
}

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'chef',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Gestion de carrière'],
    permissions: ['accounts.access_agents', ...permissions],
    agent: { id: 9, matricule: 'AR/0009/20', nom: 'Chef' },
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function mountView(component: object = ValidationsView) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/agents/:id', name: 'agents-fiche', component: { template: '<div />' } },
      { path: '/stagiaires/:id', name: 'stagiaires-fiche', component: { template: '<div />' } },
      { path: '/journaliers/jours', name: 'journaliers-jours', component: { template: '<div />' } },
      { path: '/journaliers/:id', name: 'journaliers-fiche', component: { template: '<div />' } },
      { path: '/agents/pieces', name: 'agents-pieces', component: { template: '<div />' } },
      { path: '/paie', name: 'agents-absences-paie', component: { template: '<div />' } },
      { path: '/paie-periodes', name: 'paie', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  const wrapper = mount(component, {
    global: { plugins: [PrimeVue, ToastService, router] },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

function stubBrowser() {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  )
}

describe('ValidationsView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    stubBrowser()
    setActivePinia(createPinia())
    signIn()
    vi.mocked(api.listOperations).mockResolvedValue([operation()])
    vi.mocked(api.fetchCompteur).mockResolvedValue({ a_valider: 1 })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows a new bank account beside the one it replaces', async () => {
    const compte = {
      banque_code: 'BIK',
      banque_nom: 'Banque de Kinshasa',
      numero: '0077-01',
      date_effet: '2026-12-01',
    }
    const remplace = { ...compte, banque_nom: 'Banque du Fleuve', numero: '0012-01' }
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_operation: 'compte_bancaire', compte: { ...compte, remplace } }),
      operation({ id: 2, compte: { ...compte, remplace: null } }),
      operation({ id: 3, compte: null }),
    ])
    const wrapper = await mountView()
    const comptes = wrapper.findAll('[data-test="compte-saisi"]').map((c) => c.text())
    expect(comptes).toHaveLength(2)
    expect(comptes[0]).toContain('0077-01')
    expect(comptes[0]).toContain('0012-01')
    expect(comptes[1]).toContain("Premier compte de l'agent")
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    expect(document.querySelector('[data-test="validation-dialog"]')!.textContent).toContain(
      '0077-01',
    )
    wrapper.unmount()
  })

  it("shows an emergency's care voucher, in the list and in the dialog", async () => {
    const bon = {
      id: 4,
      numero: 'BS/26/00004',
      beneficiaire: 'Kabongo Paul',
      lien_libelle: 'Enfant',
      prestataire: 'Hôpital du Fleuve',
      type_soin: 'Consultation',
      date_soins: '2026-03-05',
      motif: 'Malaise',
    }
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_operation: 'bon_urgence', bon }),
      operation({ id: 2, bon: null }),
    ])
    const wrapper = await mountView()
    const bons = wrapper.findAll('[data-test="bon-saisi"]').map((c) => c.text())
    expect(bons).toHaveLength(1)
    expect(bons[0]).toContain('BS/26/00004')
    expect(bons[0]).toContain('05/03/2026')
    expect(bons[0]).toContain('Kabongo Paul (enfant)')
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    expect(document.querySelector('[data-test="validation-dialog"]')!.textContent).toContain(
      'Malaise',
    )
    wrapper.unmount()
  })

  it('shows a loan beside the last net pay, and a change beside what is left', async () => {
    const pret = {
      nature_libelle: 'Prêt',
      montant: '1200.00',
      mensualite: '100.00',
      premier_mois: '2026-12-01',
      nombre_mois: 12,
      motif: 'Décision 14',
      reste: '900.00',
      dernier_net: { net: '800.00', mois: '2026-11' },
      changement: null,
      pret: 7,
      banque_libelle: null,
      cause: null,
      cause_libelle: null,
      reference: '',
      courrier: null,
    }
    const bancaire = {
      ...pret,
      pret: 8,
      nature_libelle: 'Prêt bancaire',
      montant: '500.00',
      banque_libelle: 'B2 — Banque B2',
      cause: 'deces' as const,
      cause_libelle: 'Décès',
      reference: 'PR-7',
      courrier: 'courrier.pdf',
    }
    const changement = {
      genre_libelle: 'Remboursement anticipé',
      premier_mois: null,
      nombre_mois: null,
      montant: '300.00',
      recu_le: '2026-12-10',
      motif: 'Versement à la caisse',
    }
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_operation: 'pret', pret }),
      operation({ id: 2, pret: { ...pret, changement } }),
      operation({ id: 3, pret: null }),
      operation({ id: 4, type_operation: 'pret', pret: bancaire }),
    ])
    const wrapper = await mountView()
    const prets = wrapper.findAll('[data-test="pret-saisi"]').map((c) => c.text())
    expect(prets).toHaveLength(3)
    expect(prets[2]).toMatch(/500,00 USD, retenus avec le décompte final/)
    expect(prets[2]).toContain('Dû à B2 — Banque B2, décès (référence PR-7)')
    expect(wrapper.get('[data-test="pret-saisi-courrier"]').attributes('href')).toBe(
      '/api/paie/prets/8/courrier/',
    )
    expect(prets[0]).toMatch(/100,00 USD par mois, 12 mois à partir de décembre 2026/)
    expect(prets[0]).toContain('800,00 USD')
    expect(prets[1]).toMatch(/300,00 USD, reçus le 10\/12\/2026/)
    expect(prets[1]).toContain('900,00 USD')
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    expect(document.querySelector('[data-test="validation-dialog"]')!.textContent).toContain(
      '800,00',
    )
    wrapper.unmount()
  })

  it('opens on À valider, with the rows and their actions', async () => {
    const wrapper = await mountView()
    expect(api.listOperations).toHaveBeenCalledWith('a_valider')
    const ligne = wrapper.get('[data-test="validation-ligne"]').text()
    expect(ligne).toContain('Mutation ou changement de fonction')
    expect(ligne).toContain('Mukendi Patrick')
    expect(wrapper.get('[data-test="validation-statut"]').text()).toBe('Validation')
    expect(wrapper.get('[data-test="attente"]').text()).toContain('2 jours')
    expect(wrapper.find('[data-test="action-valider"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="action-rejeter"]').exists()).toBe(true)
  })

  it('says why a leave goes on to the Direction RH, in the list and the dialog', async () => {
    const motif = 'Au-delà du solde : 3 jours.'
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({
        type_libelle: 'Absence',
        approbation_requise: true,
        motif_approbation: motif,
      }),
    ])
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="validation-motif-approbation"]').text()).toBe(motif)
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    const dialog = document.querySelector('[data-test="validation-dialog-motif"]')
    expect(dialog?.textContent).toContain(motif)
  })

  it('names and links the day labourer of an engagement', async () => {
    const journalier = { id: 4, nom: 'Mabiala Joël' }
    vi.mocked(api.listOperations).mockResolvedValue([operation({ agent: null, journalier })])
    const lien = (await mountView()).get('[data-test="validation-journalier"]')
    expect([lien.text(), lien.attributes('href')]).toEqual(['Mabiala Joël', '/journaliers/4'])
  })

  it('names and links the intern of an internship, which has no agent', async () => {
    const stagiaire = { id: 3, nom: 'Kalala Grâce' }
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_libelle: 'Stage', agent: null, stagiaire }),
    ])
    const wrapper = await mountView()
    const lien = wrapper.get('[data-test="validation-stagiaire"]')
    expect([lien.text(), lien.attributes('href')]).toEqual(['Kalala Grâce', '/stagiaires/3'])
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    const dialog = document.querySelector('[data-test="validation-dialog"]')
    expect(dialog?.textContent).toContain('Kalala Grâce')
  })

  it('names the month of an absence statement, which has no agent', async () => {
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_libelle: 'Relevé du mois', agent: null, mois: '2026-11' }),
    ])
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="validation-mois"]').text()).toBe('novembre 2026')
    expect(wrapper.text()).not.toContain('Voir les pièces')
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    const dialog = document.querySelector('[data-test="validation-dialog"]')
    expect(dialog?.textContent).toContain('novembre 2026')
  })

  it('links a pay closing to its month for those who open Paie only', async () => {
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_operation: 'cloture_paie', agent: null, mois: '2026-11' }),
    ])
    let wrapper = await mountView()
    expect(wrapper.get('[data-test="validation-mois"]').element.tagName).toBe('SPAN')
    wrapper.unmount()

    signIn('accounts.access_paie')
    wrapper = await mountView()
    expect(wrapper.get('[data-test="validation-mois"]').attributes('href')).toBe(
      '/paie-periodes?mois=2026-11',
    )
  })

  it('links the switch to the parallel run for those who read it only', async () => {
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ type_operation: 'bascule_paie', agent: null, mois: '2027-01' }),
    ])
    let wrapper = await mountView()
    expect(wrapper.get('[data-test="validation-mois"]').element.tagName).toBe('SPAN')
    wrapper.unmount()

    signIn('paie.view_doublepaie')
    wrapper = await mountView()
    const lien = wrapper.get('[data-test="validation-mois"]')
    expect(lien.text()).toBe('janvier 2027')
    expect(lien.attributes('href')).toBe('/paie-periodes?onglet=double')
  })

  it('does not call a rejected month incomplete: it has no pieces', async () => {
    const mois = { agent: null, mois: '2026-11', problemes: ['Soumettez depuis sa page.'] }
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({ ...mois, type_operation: 'cloture_paie', statut: 'rejetee' }),
    ])
    let wrapper = await mountView()
    expect(wrapper.find('[data-test="validation-incomplet"]').exists()).toBe(false)
    wrapper.unmount()

    vi.mocked(api.listOperations).mockResolvedValue([operation(mois)])
    wrapper = await mountView()
    expect(wrapper.find('[data-test="validation-incomplet"]').exists()).toBe(true)
  })

  it('hides Suivi outside the Direction RH', async () => {
    const wrapper = await mountView()
    expect(wrapper.find('[data-test="tab-suivi"]').exists()).toBe(false)
    signIn('validations.suivre_operations')
    const drh = await mountView()
    expect(drh.find('[data-test="tab-suivi"]').exists()).toBe(true)
  })

  it('lists my entries with their rejection reason and Soumettre', async () => {
    vi.mocked(api.listOperations).mockResolvedValue([
      operation({
        statut: 'rejetee',
        statut_libelle: 'Rejetée',
        etape: null,
        dernier_motif: 'Date d’effet erronée.',
        peut_decider: false,
        peut_soumettre: true,
        jours_attente: null,
      }),
    ])
    vi.mocked(api.soumettre).mockResolvedValue(operation())
    const wrapper = await mountView()
    await wrapper.get('[data-test="tab-mes-saisies"]').trigger('click')
    await flushPromises()
    expect(api.listOperations).toHaveBeenLastCalledWith('mes_saisies')
    expect(wrapper.get('[data-test="validation-statut"]').text()).toBe('Rejetée')
    expect(wrapper.get('[data-test="validation-motif"]').text()).toContain('Date d’effet erronée.')
    await wrapper.get('[data-test="action-soumettre"]').trigger('click')
    await flushPromises()
    expect(api.soumettre).toHaveBeenCalledWith(1)
  })

  it('validates after confirmation and refreshes the count', async () => {
    vi.mocked(api.valider).mockResolvedValue(operation({ statut: 'validee' }))
    const wrapper = await mountView()
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    expect(api.valider).not.toHaveBeenCalled()
    ;(document.querySelector('[data-test="validation-confirmer"]') as HTMLElement).click()
    await flushPromises()
    expect(api.valider).toHaveBeenCalledWith(1)
    expect(api.fetchCompteur).toHaveBeenCalled()
    expect(api.listOperations).toHaveBeenCalledTimes(2)
  })

  it('shows why a validation is refused', async () => {
    vi.mocked(api.valider).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { non_field_errors: ['Engagement : pièces manquantes.'] }),
    )
    const wrapper = await mountView()
    await wrapper.get('[data-test="action-valider"]').trigger('click')
    await flushPromises()
    ;(document.querySelector('[data-test="validation-confirmer"]') as HTMLElement).click()
    await flushPromises()
    expect(document.querySelector('[data-test="validation-erreur"]')?.textContent).toContain(
      'pièces manquantes',
    )
  })

  it('rejects only with a reason', async () => {
    vi.mocked(api.rejeter).mockResolvedValue(operation({ statut: 'rejetee' }))
    const wrapper = await mountView()
    await wrapper.get('[data-test="action-rejeter"]').trigger('click')
    await flushPromises()
    const confirmer = () =>
      (document.querySelector('[data-test="rejet-confirmer"]') as HTMLElement).click()
    confirmer()
    await flushPromises()
    expect(api.rejeter).not.toHaveBeenCalled()
    expect(document.querySelector('[data-test="rejet-dialog"]')?.textContent).toContain(
      '10 caractères',
    )
    const motif = document.querySelector('[data-test="rejet-motif"]') as HTMLTextAreaElement
    motif.value = 'La date ne correspond pas à la décision.'
    motif.dispatchEvent(new Event('input'))
    confirmer()
    await flushPromises()
    expect(api.rejeter).toHaveBeenCalledWith(1, 'La date ne correspond pas à la décision.')
  })

  it('says when nothing waits', async () => {
    vi.mocked(api.listOperations).mockResolvedValue([])
    const wrapper = await mountView()
    expect(wrapper.get('[data-test="validations-vide"]').text()).toBe('Aucune saisie à valider.')
  })
})

describe('ReglesApprobation', () => {
  const REGLES: api.RegleApprobation[] = [
    { id: 1, type_operation: 'engagement', type_libelle: 'Engagement',
      approbation_direction_rh: true, date_modification: '2026-11-26T00:00:00Z' },
    { id: 2, type_operation: 'mutation', type_libelle: 'Mutation ou changement de fonction',
      approbation_direction_rh: false, date_modification: '2026-11-26T00:00:00Z' },
  ] // prettier-ignore

  beforeEach(() => {
    vi.resetAllMocks()
    stubBrowser()
    setActivePinia(createPinia())
    vi.mocked(api.listRegles).mockResolvedValue(REGLES)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('is read-only outside the Direction RH', async () => {
    signIn()
    const wrapper = await mountView(ReglesApprobation)
    const switches = wrapper.findAll('[data-test="regle-approbation"] input')
    expect(switches).toHaveLength(2)
    expect(switches.every((s) => (s.element as HTMLInputElement).disabled)).toBe(true)
  })

  it('lets the Direction RH change a rule', async () => {
    signIn('validations.change_regleapprobation')
    vi.mocked(api.changerRegle).mockResolvedValue({ ...REGLES[1]!, approbation_direction_rh: true })
    const wrapper = await mountView(ReglesApprobation)
    await wrapper.findAll('[data-test="regle-approbation"] input')[1]!.trigger('change')
    await flushPromises()
    expect(api.changerRegle).toHaveBeenCalledWith(2, true)
  })
})

describe('validation helpers', () => {
  it('formats the waiting time', () => {
    expect([formatAttente(null), formatAttente(0), formatAttente(1), formatAttente(4)]).toEqual([
      '—',
      "Aujourd'hui",
      '1 jour',
      '4 jours',
    ])
  })

  it('tells which statuses the author may still change', () => {
    expect(['brouillon', 'rejetee', 'soumise', 'a_approuver', 'validee'].map((s) =>
      modifiable(s as api.StatutOperation))).toEqual([true, true, false, false, false]) // prettier-ignore
  })

  it('collects every message of a refusal', () => {
    expect(messagesErreur(new ApiError(400, 'x', { motif: ['Trop court.'] }))).toEqual([
      'Trop court.',
    ])
    expect(messagesErreur(new ApiError(403, 'Refusé.'))).toEqual(['Refusé.'])
  })
})
