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
import FormationsCard from '@/features/agents/components/FormationsCard.vue'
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
  enregistrerResultats: vi.fn<typeof api.enregistrerResultats>(),
  joindreCertificat: vi.fn<typeof api.joindreCertificat>(),
  fetchFormationsAgent: vi.fn<typeof api.fetchFormationsAgent>(),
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
  a_saisir: 0,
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
  presence: '',
  heures_suivies: null,
  resultat: '',
  certificat_intitule: '',
  certificat: null,
}
const DETAIL: api.SessionDetail = {
  ...SESSION,
  participants: [
    JEAN,
    { ...JEAN, id: 2, agent_nom: 'Ngoy Anne', statut: 'rejetee', rejet: 'Service fermé' },
  ],
  a_valider: 1,
  types_certificat: [{ id: 4, nom: 'Certificat' }],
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
    ? [
        'formation.add_session',
        'formation.change_session',
        'formation.add_inscription',
        'formation.change_inscription',
      ]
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

  it('enters the results of a session that is over, then a certificate', async () => {
    const suivi = { ...JEAN, presence: 'present', resultat: 'reussite' } as const
    vi.mocked(api.fetchSession).mockResolvedValue({
      ...DETAIL,
      etat: 'terminee',
      a_saisir: 1,
      participants: [suivi, { ...JEAN, id: 3, agent_nom: 'Mbala Luc' }, DETAIL.participants[1]!],
    })
    const w = await monter(true, 9)
    // One cannot leave a session already followed.
    expect(document.body.querySelectorAll('[data-test=participant-retirer]')).toHaveLength(1)
    await cliquer('session-resultats')
    expect(document.body.querySelectorAll('[data-test=resultat-ligne]')).toHaveLength(2)
    const presences = w
      .findAllComponents(Select)
      .filter((s) => s.attributes('data-test') === 'resultat-presence')
    presences[1]!.vm.$emit('update:modelValue', 'absent')
    await flushPromises()
    vi.mocked(api.enregistrerResultats).mockResolvedValue(DETAIL)
    await envoyer('resultats-dialog')
    expect(api.enregistrerResultats).toHaveBeenCalledWith(9, [
      { id: 1, presence: 'present', heures_suivies: null, resultat: 'reussite' },
      { id: 3, presence: 'absent', heures_suivies: null, resultat: '' },
    ])

    await cliquer('participant-certificat')
    const fichier = new File(['%PDF-'], 'excel.pdf', { type: 'application/pdf' })
    const champ = corps('certificat-fichier') as HTMLInputElement
    Object.defineProperty(champ, 'files', { value: [fichier] })
    champ.dispatchEvent(new Event('change'))
    await flushPromises()
    await envoyer('certificat-dialog')
    expect(api.joindreCertificat).toHaveBeenCalledWith(1, 'Excel avancé', fichier, 4)
  })

  it("shows the agent's trainings and skills", async () => {
    const suivie = {
      ...JEAN,
      session: 9,
      formation: 'Excel avancé',
      organisme: 'Institut',
      lieu: 'Kinshasa, RD Congo',
      date_debut: '2026-03-02',
      date_fin: '2026-03-06',
      presence_libelle: '',
      resultat_libelle: '',
    }
    vi.mocked(api.fetchFormationsAgent).mockResolvedValue({
      formations: [
        { ...suivie, id: 1, etat: 'prevue', heures: null },
        {
          ...suivie,
          id: 2,
          etat: 'terminee',
          heures: 14,
          presence: 'partiel',
          heures_suivies: 14,
          resultat: 'reussite',
          certificat_intitule: 'Certificat Excel',
          certificat: { id: 31, nom: 'excel.pdf' },
        },
      ],
      competences: ['Tableaux croisés'],
    })
    monte = mount(FormationsCard, { props: { agentId: 7 }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(monte.text()).toContain('À venir')
    expect(monte.text()).toContain('Présent en partie : 14 h')
    expect(monte.text()).toContain('Tableaux croisés')
    expect(monte.get('[data-test=certificat]').attributes('href')).toBe(
      '/api/agents/7/documents/31/fichier/',
    )
  })
})
