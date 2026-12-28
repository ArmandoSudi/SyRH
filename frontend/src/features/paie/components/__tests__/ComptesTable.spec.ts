import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/comptes'
import type { AgentCompte, Compte } from '@/features/paie/api/comptes'
import { ApiError } from '@/shared/utils/http'

import ComptesTable from '../ComptesTable.vue'

vi.mock('@/features/paie/api/comptes')

const compte = (id: number, numero: string): Compte => ({
  id,
  banque: 1,
  banque_code: 'BCF',
  banque_nom: 'Banque du Fleuve',
  numero,
  date_effet: '2026-01-01',
})
const ligne = (agent: number, agent_nom: string, extra: Partial<AgentCompte>): AgentCompte => ({
  agent,
  matricule: `M${agent}`,
  agent_nom,
  unite_nom: 'Service paie',
  sorti: false,
  compte: null,
  a_venir: null,
  saisie: null,
  ...extra,
})
const ecrite = { auteur: 'Ilunga Rose', motif: null }
const AGENTS = [
  ligne(1, 'Banza Élise', { compte: compte(11, '0012-01') }),
  ligne(2, 'Dikembe Paul', {}),
  ligne(3, 'Eale Jeanne', {
    saisie: { ...compte(13, '0012-03'), ...ecrite, statut: 'soumise', statut_libelle: 'Soumise' },
  }),
  ligne(4, 'Fataki Marc', {
    compte: compte(14, '0012-04'),
    saisie: {
      ...compte(24, '0012-44'),
      ...ecrite,
      statut: 'rejetee',
      statut_libelle: 'Rejetée',
      motif: 'Numéro illisible.',
    },
  }),
]

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', 'paie.view_calcul', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function monter(...permissions: string[]) {
  signIn(...permissions)
  vi.mocked(api.fetchComptes).mockResolvedValue({
    agents: AGENTS,
    banques: [{ id: 1, code: 'BCF', nom: 'Banque du Fleuve' }],
  })
  const wrapper = mount(ComptesTable, {
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: { teleport: true, RouterLink: RouterLinkStub },
    },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}
const SAISIR = 'agents.add_comptebancaire'

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  )
  vi.stubGlobal(
    'matchMedia',
    vi.fn<(q: string) => MediaQueryList>().mockReturnValue({
      matches: false,
      addEventListener: vi.fn<() => void>(),
      removeEventListener: vi.fn<() => void>(),
    } as unknown as MediaQueryList),
  )
})

afterEach(() => {
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

describe('Paie › Comptes bancaires', () => {
  it('lists, searches and filters the agents', async () => {
    const wrapper = await monter()
    const table = () => wrapper.get('[data-test="comptes"]').text()
    expect(table()).toContain('0012-01')
    expect(table()).toContain('« Numéro illisible. »')
    expect(wrapper.get('[data-test="comptes-sans"]').text()).toContain('2 agents')
    expect(wrapper.find('[data-test="compte-ouvrir"]').exists()).toBe(false)

    await wrapper.get('[data-test="comptes-recherche"]').setValue('elise 0012')
    expect(table()).toContain('Banza')
    expect(table()).not.toContain('Fataki')
    await wrapper.get('[data-test="comptes-recherche"]').setValue('')
    wrapper.getComponent(Select).vm.$emit('update:modelValue', 'sans')
    await flushPromises()
    expect(table()).not.toContain('Banza')
    expect(table()).toContain('Dikembe')
    expect(table()).toContain('Eale')
  })

  it('enters an account, and shows why it is refused', async () => {
    const wrapper = await monter(SAISIR)
    // None for the entry that waits.
    const boutons = wrapper.findAll('[data-test="compte-ouvrir"]')
    expect(boutons.map((b) => b.text())).toEqual(['Changer', 'Enregistrer', 'Corriger'])
    await boutons[1]!.trigger('click')
    const dialog = wrapper.get('[data-test="compte-dialog"]')
    expect(dialog.text()).toContain('Dikembe Paul')
    dialog.getComponent(Select).vm.$emit('update:modelValue', 1)
    await dialog.get('[data-test="compte-numero"]').setValue(' 0012-02 ')
    vi.mocked(api.saisirCompte).mockRejectedValueOnce(
      new ApiError(400, 'Refusé', {
        numero: ['Ce numéro appartient à un autre agent.'],
        agent: ['Un compte attend déjà.'],
      }),
    )
    await dialog.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[data-test="compte-erreur-numero"]').text()).toContain('autre agent')
    expect(wrapper.get('[data-test="compte-refus"]').text()).toContain('attend déjà')

    vi.mocked(api.saisirCompte).mockResolvedValueOnce({ id: 5 })
    await dialog.get('form').trigger('submit')
    await flushPromises()
    expect(api.saisirCompte).toHaveBeenLastCalledWith({
      agent: 2,
      banque: 1,
      numero: '0012-02',
      date_effet: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
    })
    expect(api.fetchComptes).toHaveBeenCalledTimes(2)
    expect(wrapper.find('[data-test="compte-dialog"]').exists()).toBe(false)
  })

  it('corrects a rejected entry, or withdraws it', async () => {
    const wrapper = await monter(SAISIR)
    const ouvrir = () => wrapper.findAll('[data-test="compte-ouvrir"]')[2]!.trigger('click')
    await ouvrir()
    expect(wrapper.get('[data-test="compte-motif-rejet"]').text()).toContain('Numéro illisible.')
    expect(wrapper.get('[data-test="compte-remplace"]').text()).toContain('0012-04')
    await wrapper.get('[data-test="compte-numero"]').setValue('0012-45')
    vi.mocked(api.corrigerCompte).mockResolvedValue({ id: 24 })
    await wrapper.get('[data-test="compte-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.corrigerCompte).toHaveBeenCalledWith(24, {
      banque: 1,
      numero: '0012-45',
      date_effet: '2026-01-01',
    })
    await ouvrir()
    vi.mocked(api.retirerCompte).mockResolvedValue()
    await wrapper.get('[data-test="compte-retirer"]').trigger('click')
    await flushPromises()
    expect(api.retirerCompte).toHaveBeenCalledWith(24)
  })
})
