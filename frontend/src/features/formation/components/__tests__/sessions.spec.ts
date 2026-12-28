import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AutoComplete from 'primevue/autocomplete'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as catalogue from '@/features/formation/api/catalogue'
import * as api from '@/features/formation/api/sessions'
import SessionsTab from '@/features/formation/components/SessionsTab.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/formation/api/sessions', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchSessions: vi.fn<typeof api.fetchSessions>(),
  fetchSession: vi.fn<typeof api.fetchSession>(),
  enregistrerSession: vi.fn<typeof api.enregistrerSession>(),
  inscrireAgents: vi.fn<typeof api.inscrireAgents>(),
  validerInscriptions: vi.fn<typeof api.validerInscriptions>(),
  annulerSession: vi.fn<typeof api.annulerSession>(),
  retirerInscription: vi.fn<typeof api.retirerInscription>(),
}))
vi.mock('@/features/formation/api/catalogue', async (reel) => ({
  ...(await reel<typeof catalogue>()),
  fetchFormations: vi.fn<typeof catalogue.fetchFormations>(),
  fetchOrganismes: vi.fn<typeof catalogue.fetchOrganismes>(),
}))

const SESSION: api.Session = {
  id: 9,
  formation: 3,
  formation_intitule: 'Excel avancé',
  organisme: 5,
  organisme_nom: 'Académie des télécoms',
  a_distance: false,
  ville: 'Genève',
  pays: 'Suisse',
  lieu: 'Genève, Suisse',
  a_l_etranger: true,
  date_debut: '2026-03-02',
  date_fin: '2026-03-06',
  heures: 21,
  cout: '900.00',
  devise: 'USD',
  taux: null,
  places: 4,
  etat: 'prevue',
  etat_libelle: 'Prévue',
  motif_annulation: '',
  inscrits: 2,
  valides: 1,
}
const JEAN: api.Participant = {
  id: 1,
  agent: 7,
  agent_nom: 'Kabongo Jean',
  matricule: 'B/1',
  unite: 'Service Social',
  statut: 'validee',
  statut_libelle: 'Validée',
  rejet: null,
  retiree: false,
  motif_retrait: '',
}
const DETAIL: api.SessionDetail = {
  ...SESSION,
  participants: [
    JEAN,
    { ...JEAN, id: 2, agent_nom: 'Ngoy Anne', statut: 'rejetee', rejet: 'Service fermé' },
  ],
  a_valider: 1,
}
const corps = (nom: string) => document.body.querySelector<HTMLElement>(`[data-test=${nom}]`)
const cliquer = async (nom: string) => {
  corps(nom)!.click()
  await flushPromises()
}
const envoyer = async (dialogue: string) => {
  corps(dialogue)!.querySelector('form')!.dispatchEvent(new Event('submit'))
  await flushPromises()
}

let monte: ReturnType<typeof mount> | undefined
async function monter(ecrit = true, ouvrir: number | null = null) {
  setActivePinia(createPinia())
  const permissions = ecrit
    ? ['formation.add_session', 'formation.change_session', 'formation.add_inscription']
    : []
  useAuthStore().user = { permissions } as never
  monte = mount(SessionsTab, {
    props: { ouvrir },
    global: { plugins: [PrimeVue, ToastService], stubs: { RouterLink: RouterLinkStub } },
    attachTo: document.body,
  })
  await flushPromises()
  return monte
}

beforeEach(() => {
  window.matchMedia = vi.fn<typeof window.matchMedia>().mockReturnValue({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  } as unknown as MediaQueryList)
  vi.mocked(api.fetchSessions).mockResolvedValue([SESSION])
  vi.mocked(api.fetchSession).mockResolvedValue(DETAIL)
  vi.mocked(catalogue.fetchFormations).mockResolvedValue([
    { id: 3, intitule: 'Excel avancé', duree_heures: 21, actif: true },
    { id: 4, intitule: 'Windows XP', duree_heures: 7, actif: false },
  ] as never)
  vi.mocked(catalogue.fetchOrganismes).mockResolvedValue([
    { id: 5, nom: 'Académie des télécoms', ville: 'Genève', pays: 'Suisse', actif: true },
  ] as never)
})
afterEach(() => {
  monte?.unmount()
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('the training sessions', () => {
  it('lists those of a year, then opens one', async () => {
    const w = await monter(false)
    expect(api.fetchSessions).toHaveBeenCalledWith(new Date().getFullYear())
    expect(w.text()).toContain("À l'étranger")
    expect(w.text()).toContain('1 à valider')
    expect(corps('sessions-ajouter')).toBeNull()
    await cliquer('session')
    expect(w.text()).toContain('900,00')
    expect(w.text()).toContain('Service fermé')
    expect(corps('session-corriger')).toBeNull()
    expect(corps('participant-retirer')).toBeNull()
    await cliquer('session-retour')
    expect(api.fetchSessions).toHaveBeenCalledTimes(2)
  })

  it('proposes the place and the length, without what left the catalogue', async () => {
    const w = await monter()
    await cliquer('sessions-ajouter')
    const [formation, organisme] = w.findAllComponents(Select)
    expect(formation!.props('options')).toHaveLength(1)
    formation!.vm.$emit('update:modelValue', 3)
    organisme!.vm.$emit('update:modelValue', 5)
    const dates = w.findAllComponents(DatePicker).slice(-2)
    dates[0]!.vm.$emit('update:modelValue', new Date(2026, 2, 2))
    dates[1]!.vm.$emit('update:modelValue', new Date(2026, 2, 6))
    await flushPromises()
    vi.mocked(api.enregistrerSession).mockResolvedValue(DETAIL)
    await envoyer('session-dialog')
    expect(api.enregistrerSession).toHaveBeenCalledWith(null, {
      formation: 3,
      organisme: 5,
      a_distance: false,
      ville: 'Genève',
      pays: 'Suisse',
      date_debut: '2026-03-02',
      date_fin: '2026-03-06',
      heures: 21,
      cout: null,
      devise: 'USD',
      taux: null,
      places: null,
    })
    expect(api.fetchSession).toHaveBeenCalledWith(9)
  })

  it('enrols agents, naming who cannot come, and validates', async () => {
    const w = await monter(true, 9)
    await cliquer('session-inscrire')
    w.findComponent(AutoComplete).vm.$emit('update:modelValue', [{ id: 7 }, { id: 8 }])
    vi.mocked(api.inscrireAgents).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', { agents: ["Ngoy Anne n'est pas en service."] }, {}),
    )
    await envoyer('inscrire-dialog')
    expect(corps('inscrire-dialog')!.textContent).toContain('Ngoy Anne')
    vi.mocked(api.inscrireAgents).mockResolvedValue(DETAIL)
    await envoyer('inscrire-dialog')
    expect(api.inscrireAgents).toHaveBeenLastCalledWith(9, [7, 8])
    vi.mocked(api.validerInscriptions).mockResolvedValue({ ...DETAIL, a_valider: 0 })
    await cliquer('session-valider')
    expect(corps('session-valider')).toBeNull()
  })

  it('withdraws an agent and cancels the session with a reason', async () => {
    await monter(true, 9)
    for (const [bouton, faire, cible] of [
      ['participant-retirer', api.retirerInscription, 1],
      ['session-annuler', api.annulerSession, 9],
    ] as const) {
      await cliquer(bouton)
      const motif = corps('motif-texte') as HTMLTextAreaElement
      motif.value = ' Malade '
      motif.dispatchEvent(new Event('input'))
      vi.mocked(faire).mockResolvedValue(undefined as never)
      await envoyer('motif-dialog')
      expect(faire).toHaveBeenCalledWith(cible, 'Malade')
    }
  })
})
