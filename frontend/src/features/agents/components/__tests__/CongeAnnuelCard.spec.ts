import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/features/agents/api/conges'
import type { Conges } from '@/features/agents/api/conges'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as validations from '@/features/validations/api/validations'
import type { StatutOperation } from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

import CongeAnnuelCard from '../CongeAnnuelCard.vue'

vi.mock('@/features/agents/api/conges', async (original) => ({
  ...(await original<typeof api>()),
  fetchConges: vi.fn<typeof api.fetchConges>(),
  enregistrerSoldeInitial: vi.fn<typeof api.enregistrerSoldeInitial>(),
  corrigerSoldeInitial: vi.fn<typeof api.corrigerSoldeInitial>(),
}))
vi.mock('@/features/validations/api/validations')

function conges(extra: Partial<Conges> = {}, conge: Partial<api.AnneeConge> = {}): Conges {
  return {
    annee: 2026,
    aujourdhui: '2026-12-07',
    premiere_annee: 2024,
    solde_initial: null,
    conge: {
      annee: 2026, report: 4, report_initial: false, mois: 11, acquis: 12, mois_annee: 12,
      droit: 13, bonus: 1, pris: 10, en_attente: 2, perdus: 0, solde: 4,
      conges: [{ id: 5, type_nom: 'Congé annuel', date_debut: '2026-03-09',
                 date_fin: '2026-03-20', fin_effective: '2026-03-20', statut: 'validee',
                 jours: 10 }],
      ...conge,
    },
    ...extra,
  } // prettier-ignore
}

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1, username: 'perso', first_name: '', last_name: '', email: '',
    groups: [], permissions: ['accounts.access_agents', ...permissions], agent: null,
    recoit_alertes: false, resume_quotidien: true, inactivite: 30,
  } // prettier-ignore
}

function initial(statut: StatutOperation, auteur = 1) {
  return {
    id: 2, annee: 2025, jours: 7.5, motif: 'Reprise du registre papier',
    operation: { id: 40, type_operation: 'solde_conge', statut, statut_libelle: statut,
                 auteur, dernier_motif: statut === 'rejetee' ? 'Chiffre à revoir' : null },
  } // prettier-ignore
}

async function mountCard() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' } }],
  })
  await router.push('/')
  const wrapper = mount(CongeAnnuelCard, {
    props: { agentId: 7 },
    global: { plugins: [PrimeVue, ToastService, router] },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('CongeAnnuelCard', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal(
      'matchMedia',
      vi.fn<() => Partial<MediaQueryList>>(() => ({
        matches: false,
        addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
        removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
      })),
    )
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    setActivePinia(createPinia())
    signIn()
    vi.mocked(api.fetchConges).mockResolvedValue(conges())
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('shows each term of the balance and the year’s leave', async () => {
    const wrapper = await mountCard()
    expect(api.fetchConges).toHaveBeenCalledWith(7, undefined)
    expect(wrapper.get('[data-test="conge-report"]').text()).toContain('4 jours')
    expect(wrapper.get('[data-test="conge-report"]').text()).toContain('avant le 31/12/2026')
    const acquis = wrapper.get('[data-test="conge-acquis"]').text()
    expect(acquis).toContain('12 jours à ce jour')
    expect(acquis).toContain("13 jours pour l'année")
    expect(wrapper.get('[data-test="conge-bonus"]').text()).toContain("1 jour d'ancienneté")
    expect(wrapper.get('[data-test="conge-pris"]').text()).toBe('10 jours')
    expect(wrapper.get('[data-test="conge-attente"]').text()).toBe('2 jours')
    expect(wrapper.get('[data-test="conge-solde"]').text()).toBe('4 jours')
    expect(wrapper.find('[data-test="conge-perdus"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="conge-au-dela"]').exists()).toBe(false)
    expect(wrapper.get('[data-test="conge-ligne"]').text()).toContain('10 jours ouvrés')
    // No right to record the opening balance.
    expect(wrapper.find('[data-test="conge-initial-ajouter"]').exists()).toBe(false)
  })

  it('shows the days lost and warns beyond the balance', async () => {
    vi.mocked(api.fetchConges).mockResolvedValue(
      conges({ annee: 2025 }, { annee: 2025, perdus: 1.5, solde: -2 }),
    )
    const wrapper = await mountCard()
    expect(wrapper.get('[data-test="conge-perdus"]').text()).toContain('1,5 jours')
    expect(wrapper.get('[data-test="conge-termes"]').text()).toContain('Perdus')
    expect(wrapper.get('[data-test="conge-solde"]').classes()).toContain('negatif')
    expect(wrapper.get('[data-test="conge-au-dela"]').text()).toContain(
      'Au-delà du solde : 2 jours',
    )
    // A past year shows the year's entitlement only.
    expect(wrapper.get('[data-test="conge-acquis"]').text()).not.toContain('à ce jour')
  })

  it('says this year’s carried days are at risk, not yet lost', async () => {
    vi.mocked(api.fetchConges).mockResolvedValue(conges({}, { perdus: 4 }))
    const wrapper = await mountCard()
    expect(wrapper.get('[data-test="conge-termes"]').text()).toContain('À perdre')
    expect(wrapper.get('[data-test="conge-perdus"]').text()).toContain("d'ici le 31/12/2026")
  })

  it('changes year with the picker', async () => {
    const wrapper = await mountCard()
    const select = wrapper.findComponent({ name: 'Select' })
    expect(select.props('options')).toEqual([2027, 2026, 2025, 2024])
    await select.vm.$emit('update:modelValue', 2025)
    await flushPromises()
    expect(api.fetchConges).toHaveBeenLastCalledWith(7, 2025)
  })

  it('says when there is nothing to compute', async () => {
    vi.mocked(api.fetchConges).mockResolvedValue(conges({ conge: null, premiere_annee: null }))
    const wrapper = await mountCard()
    expect(wrapper.find('[data-test="conge-sans-contrat"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="conge-annee"]').exists()).toBe(false)
  })

  it('records the opening balance and shows errors on their fields', async () => {
    signIn('agents.add_soldeconge', 'agents.change_soldeconge')
    vi.mocked(api.enregistrerSoldeInitial)
      .mockRejectedValueOnce(new ApiError(400, 'x', { motif: ['Indiquez le motif.'] }))
      .mockResolvedValueOnce(initial('brouillon'))
    const wrapper = await mountCard()
    await wrapper.get('[data-test="conge-initial-ajouter"]').trigger('click')
    await flushPromises()
    const nombres = wrapper.findAllComponents({ name: 'InputNumber' })
    await nombres[1]!.vm.$emit('update:modelValue', 7.5)
    el('conge-initial-enregistrer').click()
    await flushPromises()
    expect(api.enregistrerSoldeInitial).toHaveBeenCalledWith(7, {
      annee: 2026,
      jours: 7.5,
      motif: '',
    })
    expect(el('conge-initial-dialog').textContent).toContain('Indiquez le motif.')
    el('conge-initial-enregistrer').click()
    await flushPromises()
    expect(api.enregistrerSoldeInitial).toHaveBeenCalledTimes(2)
    expect(api.fetchConges).toHaveBeenCalledTimes(2)
  })

  it('submits a draft opening balance and corrects a rejected one', async () => {
    signIn('agents.add_soldeconge', 'agents.change_soldeconge')
    vi.mocked(api.fetchConges).mockResolvedValue(conges({ solde_initial: initial('brouillon') }))
    vi.mocked(validations.soumettre).mockResolvedValue({} as validations.Operation)
    const wrapper = await mountCard()
    expect(wrapper.get('[data-test="conge-initial"]').text()).toContain('7,5 jours')
    expect(wrapper.find('[data-test="conge-initial-ajouter"]').exists()).toBe(false)
    await wrapper.get('[data-test="conge-initial-soumettre"]').trigger('click')
    await flushPromises()
    expect(validations.soumettre).toHaveBeenCalledWith(40)

    vi.mocked(api.fetchConges).mockResolvedValue(conges({ solde_initial: initial('rejetee', 2) }))
    vi.mocked(api.corrigerSoldeInitial).mockResolvedValue(initial('rejetee', 2))
    const rejete = await mountCard()
    expect(rejete.get('[data-test="conge-initial-rejet"]').text()).toContain('Chiffre à revoir')
    expect(rejete.find('[data-test="conge-initial-soumettre"]').exists()).toBe(false)
    await rejete.get('[data-test="conge-initial-corriger"]').trigger('click')
    await flushPromises()
    el('conge-initial-enregistrer').click()
    await flushPromises()
    expect(api.corrigerSoldeInitial).toHaveBeenCalledWith(7, {
      annee: 2025,
      jours: 7.5,
      motif: 'Reprise du registre papier',
    })
  })

  it('leaves a validated opening balance alone', async () => {
    signIn('agents.add_soldeconge', 'agents.change_soldeconge')
    vi.mocked(api.fetchConges).mockResolvedValue(conges({ solde_initial: initial('validee') }))
    const wrapper = await mountCard()
    expect(wrapper.find('[data-test="conge-initial-corriger"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="conge-initial-soumettre"]').exists()).toBe(false)
  })
})

describe('formatJours', () => {
  it('says jour or jours, with a comma', () => {
    expect([0, 1, 2, 2.5, -1, -3].map(api.formatJours)).toEqual([
      '0 jour', '1 jour', '2 jours', '2,5 jours', '-1 jour', '-3 jours',
    ]) // prettier-ignore
  })
})
