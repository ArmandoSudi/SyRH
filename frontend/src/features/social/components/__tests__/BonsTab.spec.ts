import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AutoComplete from 'primevue/autocomplete'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'
import ToggleSwitch from 'primevue/toggleswitch'

import * as agentsApi from '@/features/agents/api/agents'
import type { AgentResume } from '@/features/agents/api/agents'
import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/social/api/bons'
import type { Bon, BonDetail, Couverture } from '@/features/social/api/bons'
import * as prestatairesApi from '@/features/social/api/prestataires'
import type { Prestataire } from '@/features/social/api/prestataires'
import BonsTab from '@/features/social/components/BonsTab.vue'
import { ApiError, telecharger } from '@/shared/utils/http'

vi.mock('@/features/social/api/bons', async (original) => ({
  ...(await original<typeof api>()),
  fetchBons: vi.fn<typeof api.fetchBons>(),
  fetchBon: vi.fn<typeof api.fetchBon>(),
  fetchCouverture: vi.fn<typeof api.fetchCouverture>(),
  fetchValidite: vi.fn<typeof api.fetchValidite>(),
  emettreBon: vi.fn<typeof api.emettreBon>(),
  saisirUrgence: vi.fn<typeof api.saisirUrgence>(),
  corrigerUrgence: vi.fn<typeof api.corrigerUrgence>(),
  utiliserBon: vi.fn<typeof api.utiliserBon>(),
  retirerUtilisation: vi.fn<typeof api.retirerUtilisation>(),
  annulerBon: vi.fn<typeof api.annulerBon>(),
  fetchBonsARevoir: vi.fn<typeof api.fetchBonsARevoir>(),
  imprimerBon: vi.fn<typeof api.imprimerBon>(),
  verifierCode: vi.fn<typeof api.verifierCode>(),
  fetchTypesSoin: vi.fn<typeof api.fetchTypesSoin>(),
  creerTypeSoin: vi.fn<typeof api.creerTypeSoin>(),
  corrigerTypeSoin: vi.fn<typeof api.corrigerTypeSoin>(),
}))
vi.mock('@/features/social/api/prestataires', async (original) => ({
  ...(await original<typeof prestatairesApi>()),
  fetchPrestataires: vi.fn<typeof prestatairesApi.fetchPrestataires>(),
}))
vi.mock('@/features/agents/api/agents', async (original) => ({
  ...(await original<typeof agentsApi>()),
  fetchAgent: vi.fn<typeof agentsApi.fetchAgent>(),
}))

vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof import('@/shared/utils/http')>()),
  telecharger: vi.fn<typeof telecharger>(),
}))

const bon = (id: number, extra: Partial<Bon> = {}): Bon => ({
  id,
  numero: `BS/26/0000${id}`,
  agent: 7,
  agent_matricule: 'AR/0007/20',
  agent_nom: 'Kabongo Jean',
  conjoint: null,
  enfant: null,
  beneficiaire_nom: 'Kabongo Jean',
  beneficiaire_naissance: '1980-05-05',
  lien: 'agent',
  lien_libelle: 'Agent',
  prestataire: 1,
  prestataire_nom: 'Hôpital du Fleuve',
  type_soin: 1,
  type_soin_nom: 'Consultation',
  date_emission: '2026-03-10',
  date_fin: '2026-04-08',
  urgence: false,
  date_soins: null,
  motif: '',
  validation: null,
  emetteur: 'Mbuyi Anne',
  statut: 'emis',
  statut_libelle: 'Émis',
  ...extra,
})
const impression = (rang: number) => ({ rang, le: '2026-03-10T09:00:00Z', par: 'Mbuyi Anne' })
const SORT = {
  expire: false,
  utilisation: null,
  annulation: null,
  a_revoir: '',
  peut_annuler: true,
}
const detail = (id: number, prints = 0, extra: Partial<BonDetail> = {}): BonDetail => ({
  ...bon(id),
  impressions: Array.from({ length: prints }, (_, i) => impression(i + 1)),
  ...SORT,
  ...extra,
})
const rejete = bon(2, {
  enfant: 9,
  beneficiaire_nom: 'Kabongo Paul',
  lien: 'enfant',
  lien_libelle: 'Enfant',
  urgence: true,
  date_soins: '2026-03-05',
  date_fin: '2026-03-05',
  motif: 'Malaise',
  statut: '',
  statut_libelle: '',
  validation: {
    statut: 'rejetee',
    statut_libelle: 'Rejetée',
    dernier_motif: 'Motif trop vague',
    peut_corriger: true,
  },
})
const conventionDu = (debut: string, fin: string | null) => ({
  id: 1,
  prestataire: 1,
  numero: '',
  date_debut: debut,
  date_fin: fin,
  etat: 'en_vigueur' as const,
  etat_libelle: '',
})
const prestataire = (id: number, nom: string, debut: string, fin: string | null) =>
  ({
    id,
    nom,
    type_libelle: 'Hôpital',
    ville: 'Kinshasa',
    conventions: [conventionDu(debut, fin)],
  }) as unknown as Prestataire
const agent = {
  id: 7,
  matricule: 'AR/0007/20',
  nom: 'Kabongo',
  postnom: '',
  prenom: 'Jean',
} as AgentResume
const COUVERTURE: Couverture = {
  refus: '',
  personnes: [
    {
      lien: 'agent',
      lien_libelle: 'Agent',
      id: 7,
      nom: 'Kabongo Jean',
      naissance: '1980-05-05',
      refus: '',
    },
    {
      lien: 'conjoint',
      lien_libelle: 'Épouse',
      id: 3,
      nom: 'Mbuyi Anne',
      naissance: '1985-02-02',
      refus: "Ce dépendant n'est pas encore validé.",
    },
    {
      lien: 'enfant',
      lien_libelle: 'Enfant',
      id: 9,
      nom: 'Kabongo Paul',
      naissance: '2012-01-01',
      refus: '',
    },
  ],
}

const ECRIRE = [
  'add_bondesoins',
  'change_bondesoins',
  'add_typesoin',
  'change_typesoin',
  'add_impressionbon',
  'add_utilisationbon',
  'change_utilisationbon',
].map((p) => `social.${p}`)
async function monter(permissions = ECRIRE) {
  useAuthStore().user = {
    id: 1,
    username: 'social',
    first_name: '',
    last_name: '',
    email: '',
    groups: [],
    permissions: ['accounts.access_social', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
  const wrapper = mount(BonsTab, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
  })
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof monter>>
const t = (nom: string) => `[data-test="${nom}"]`
async function regler(wrapper: Wrapper, genre: object, nom: string, valeur: unknown) {
  const champ = wrapper
    .findAllComponents(genre)
    .find((c) => c.attributes('data-test') === nom || c.props('dataTest') === nom)!
  champ.vm.$emit('update:modelValue', valeur)
  await flushPromises()
}
const options = (wrapper: Wrapper, nom: string) =>
  wrapper
    .findAllComponents(Select)
    .find((c) => c.attributes('data-test') === nom)!
    .props('options') as { label: string; value: unknown }[]

describe('BonsTab', () => {
  beforeEach(() => {
    vi.useFakeTimers({ now: new Date(2026, 2, 10, 9), toFake: ['Date'] })
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
    setActivePinia(createPinia())
    vi.mocked(api.fetchBons).mockResolvedValue({ count: 2, results: [rejete, bon(1)] })
    vi.mocked(api.fetchBon).mockImplementation(async (id) =>
      id === 2 ? { ...rejete, impressions: [], ...SORT, peut_annuler: false } : detail(id),
    )
    vi.mocked(api.fetchBonsARevoir).mockResolvedValue([])
    vi.mocked(api.fetchTypesSoin).mockResolvedValue([
      { id: 1, nom: 'Consultation', propose: true },
      { id: 2, nom: 'Optique', propose: false },
    ])
    vi.mocked(api.fetchCouverture).mockResolvedValue(COUVERTURE)
    vi.mocked(api.fetchValidite).mockResolvedValue({ fin: '2026-04-08', raison: '' })
    vi.mocked(agentsApi.fetchAgent).mockResolvedValue(agent)
    vi.mocked(prestatairesApi.fetchPrestataires).mockResolvedValue([
      prestataire(1, 'Hôpital du Fleuve', '2020-01-01', null),
      prestataire(2, 'Ancien', '2020-01-01', '2026-03-09'),
    ])
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  it('lists the vouchers with their state', async () => {
    const wrapper = await monter()
    expect(wrapper.find(t('bons-compte')).text()).toBe('2 bons')
    const texte = wrapper.find(t('bons')).text()
    expect(texte).toContain('Enfant de Kabongo Jean')
    expect(texte).toContain('soins du 05/03/2026')
    expect(texte).toContain("jusqu'au 08/04/2026")
    expect(wrapper.findAll(t('bon-statut')).map((s) => s.text())).toEqual([
      'UrgenceRejetée',
      'Émis',
    ])
  })

  it('says when there is none, and when the list fails', async () => {
    vi.mocked(api.fetchBons).mockResolvedValueOnce({ count: 0, results: [] })
    expect((await monter()).find(t('bons-vide')).text()).toBe('Aucun bon émis.')
    vi.mocked(api.fetchBons).mockRejectedValueOnce(new Error('Panne'))
    expect((await monter()).find(t('bons-erreur')).text()).toContain('Panne')
  })

  it('filters on the server, from the first page', async () => {
    const wrapper = await monter()
    await regler(wrapper, Select, 'bons-prestataire', 1)
    await regler(wrapper, DatePicker, 'bons-debut', new Date(2026, 2, 1))
    await vi.waitFor(() =>
      expect(api.fetchBons).toHaveBeenLastCalledWith(
        expect.objectContaining({ prestataire: 1, debut: '2026-03-01', page: 1 }),
      ),
    )
    await wrapper.find(t('bons-effacer')).trigger('click')
    await vi.waitFor(() =>
      expect(api.fetchBons).toHaveBeenLastCalledWith(
        expect.objectContaining({ prestataire: null, debut: null }),
      ),
    )
  })

  it('only reads for the Direction RH', async () => {
    const wrapper = await monter([])
    for (const nom of ['bons-nouveau', 'bons-urgence', 'bons-types'])
      expect(wrapper.find(t(nom)).exists()).toBe(false)
    await wrapper.findAll(t('bon'))[1]!.trigger('click')
    expect(wrapper.find(t('bon-fiche')).text()).toContain('Mbuyi Anne')
  })

  it('issues a voucher among those covered, and shows its last day before', async () => {
    vi.mocked(api.emettreBon).mockResolvedValue(bon(3))
    vi.mocked(api.fetchValidite).mockResolvedValue({ fin: '2026-03-19', raison: 'Limite.' })
    const wrapper = await monter()
    await wrapper.find(t('bons-nouveau')).trigger('click')
    await regler(wrapper, AutoComplete, 'bon-agent', agent)
    expect(api.fetchCouverture).toHaveBeenLastCalledWith(7, '2026-03-10')
    expect(options(wrapper, 'bon-beneficiaire').map((o) => o.value)).toEqual([
      'agent:7',
      'enfant:9',
    ])
    expect(wrapper.find(t('bon-exclus')).text()).toContain("Mbuyi Anne : Ce dépendant n'est pas")
    // Neither the provider without an agreement today, nor the closed care type.
    expect(options(wrapper, 'bon-prestataire').map((o) => o.value)).toEqual([1])
    expect(options(wrapper, 'bon-type')).toHaveLength(1)

    await regler(wrapper, Select, 'bon-beneficiaire', 'enfant:9')
    await regler(wrapper, Select, 'bon-prestataire', 1)
    await regler(wrapper, Select, 'bon-type', 1)
    expect(wrapper.find(t('bon-validite')).text()).toBe("Valable jusqu'au 19/03/2026. Limite.")
    await wrapper.find(`${t('bon-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(api.emettreBon).toHaveBeenCalledWith({
      agent: 7,
      conjoint: null,
      enfant: 9,
      prestataire: 1,
      type_soin: 1,
    })
    expect(wrapper.find(t('bon-fiche')).exists()).toBe(true)
  })

  it('names an agent who is not covered and issues nothing', async () => {
    const refus = "Dernier jour de service de l'agent : 09/03/2026."
    vi.mocked(api.fetchCouverture).mockResolvedValue({ refus, personnes: [] })
    const wrapper = await monter()
    await wrapper.find(t('bons-nouveau')).trigger('click')
    await regler(wrapper, AutoComplete, 'bon-agent', agent)
    expect(wrapper.find(t('bon-non-couvert')).text()).toContain(refus)
    expect(wrapper.find(t('bon-enregistrer')).attributes('disabled')).toBeDefined()
  })

  it('shows a refusal of the server beside its field', async () => {
    vi.mocked(api.emettreBon).mockRejectedValue(
      new ApiError(400, 'Refusé', { type_soin: ['Choisissez le type de soin.'] }),
    )
    const wrapper = await monter()
    await wrapper.find(t('bons-nouveau')).trigger('click')
    await wrapper.find(`${t('bon-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(wrapper.find(t('bon-dialog')).text()).toContain('Choisissez le type de soin.')
  })

  it('asks for the day of an emergency, and offers who was covered then', async () => {
    vi.mocked(api.saisirUrgence).mockResolvedValue(rejete)
    const wrapper = await monter()
    await wrapper.find(t('bons-urgence')).trigger('click')
    await regler(wrapper, AutoComplete, 'bon-agent', agent)
    expect(api.fetchCouverture).not.toHaveBeenCalled()
    await regler(wrapper, DatePicker, 'bon-date-soins', new Date(2026, 2, 5))
    expect(api.fetchCouverture).toHaveBeenLastCalledWith(7, '2026-03-05')
    expect(options(wrapper, 'bon-prestataire').map((o) => o.value)).toEqual([1, 2])
    await regler(wrapper, Select, 'bon-prestataire', 2)
    await regler(wrapper, Select, 'bon-type', 1)
    await wrapper.find(t('bon-motif')).setValue(' Malaise ')
    await wrapper.find(`${t('bon-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(api.saisirUrgence).toHaveBeenCalledWith(
      expect.objectContaining({ date_soins: '2026-03-05', motif: 'Malaise', prestataire: 2 }),
    )
    expect(api.fetchValidite).not.toHaveBeenCalled()
  })

  it('corrects a rejected emergency, already filled', async () => {
    vi.mocked(api.corrigerUrgence).mockResolvedValue(rejete)
    const wrapper = await monter()
    await wrapper.findAll(t('bon'))[0]!.trigger('click')
    expect(wrapper.find(t('bon-attente')).text()).toContain('Motif trop vague')
    await wrapper.find(t('bon-corriger')).trigger('click')
    await flushPromises()
    await wrapper.find(`${t('bon-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(api.corrigerUrgence).toHaveBeenCalledWith(2, {
      agent: 7,
      conjoint: null,
      enfant: 9,
      prestataire: 1,
      type_soin: 1,
      date_soins: '2026-03-05',
      motif: 'Malaise',
    })
  })

  it('prints, then shows the print on the card', async () => {
    const fichier = { nom: 'bon.pdf', contenu: new Blob() }
    vi.mocked(api.imprimerBon).mockResolvedValue(fichier)
    const wrapper = await monter()
    await wrapper.findAll(t('bon'))[1]!.trigger('click')
    await flushPromises()
    expect(wrapper.find(t('bon-impressions')).text()).toContain('Jamais imprimé.')
    vi.mocked(api.fetchBon).mockResolvedValue(detail(1, 1))
    await wrapper.find(t('bon-imprimer')).trigger('click')
    await flushPromises()
    expect(api.imprimerBon).toHaveBeenCalledWith(1)
    expect(telecharger).toHaveBeenCalledWith(fichier)
    expect(wrapper.find(t('bon-impressions')).text()).toContain('Original')
    expect(wrapper.find(t('bon-imprimer')).text()).toBe('Réimprimer')
  })

  it('warns before a duplicate, and says why a print is refused', async () => {
    vi.mocked(api.fetchBon).mockResolvedValue(detail(1, 2))
    vi.mocked(api.imprimerBon).mockRejectedValue(new Error('Panne'))
    const wrapper = await monter()
    await wrapper.findAll(t('bon'))[1]!.trigger('click')
    await flushPromises()
    expect(wrapper.find(t('bon-impressions')).text()).toContain('Duplicata n° 1')
    await wrapper.find(t('bon-imprimer')).trigger('click')
    expect(api.imprimerBon).not.toHaveBeenCalled()
    expect(wrapper.find(t('bon-avertir')).text()).toMatch(/Duplicata n°\s+2/)
    await wrapper.find(t('bon-duplicata')).trigger('click')
    await flushPromises()
    expect(wrapper.find(t('bon-impression-refus')).text()).toBe('Panne')
    expect(telecharger).not.toHaveBeenCalled()
  })

  it('prints neither for the Direction RH nor an emergency that does not count', async () => {
    const direction = await monter([])
    await direction.findAll(t('bon'))[1]!.trigger('click')
    await flushPromises()
    expect(direction.find(t('bon-impressions')).exists()).toBe(true)
    expect(direction.find(t('bon-imprimer')).exists()).toBe(false)
    const social = await monter()
    await social.findAll(t('bon'))[0]!.trigger('click')
    await flushPromises()
    expect(social.find(t('bon-imprimer')).exists()).toBe(false)
  })

  it('checks a code and shows the genuine voucher', async () => {
    vi.mocked(api.verifierCode).mockResolvedValue(detail(1, 2, { statut: 'expire', expire: true }))
    const wrapper = await monter([])
    await wrapper.find(t('bons-verifier')).trigger('click')
    await wrapper.find(t('verifier-code')).setValue('k7qf 2m9x')
    await wrapper.find(`${t('verifier-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(api.verifierCode).toHaveBeenCalledWith('k7qf 2m9x')
    expect(wrapper.find(t('verifier-trouve')).text()).toContain('imprimé 2 fois')
    expect(wrapper.find(t('verifier-expire')).text()).toContain('08/04/2026')
    expect(wrapper.find(`${t('verifier-dialog')} ${t('bon-fiche')}`).text()).toContain('Kabongo')
    // Another code being typed is not the one that was found.
    await wrapper.find(t('verifier-code')).setValue('k')
    expect(wrapper.find(t('verifier-trouve')).exists()).toBe(false)
  })

  it('says of a genuine voucher that it was used, or cancelled', async () => {
    const wrapper = await monter([])
    await wrapper.find(t('bons-verifier')).trigger('click')
    const verifier = async (lu: Partial<BonDetail>) => {
      vi.mocked(api.verifierCode).mockResolvedValue(detail(1, 1, lu))
      await wrapper.find(`${t('verifier-dialog')} form`).trigger('submit')
      await flushPromises()
    }
    await verifier({
      statut: 'utilise',
      utilisation: { date_soins: '2026-03-20', le: '2026-03-21T08:00:00Z', par: null },
    })
    expect(wrapper.find(t('verifier-utilise')).text()).toContain('20/03/2026')
    await verifier({
      statut: 'annule',
      annulation: { motif: 'Agent parti', le: '2026-03-21T08:00:00Z', par: null },
    })
    expect(wrapper.find(t('verifier-annule')).exists()).toBe(true)
    expect(wrapper.find(t('bon-annule')).text()).toContain('Agent parti')
    // Compared with a paper only: nothing to do from here.
    expect(wrapper.find(t('bon-sort')).exists()).toBe(false)
  })

  it('marks a voucher used, then withdraws the mark', async () => {
    const refus = 'Indiquez un jour entre le 10/03/2026 et le 10/03/2026.'
    vi.mocked(api.utiliserBon).mockRejectedValueOnce(
      new ApiError(400, 'x', { date_soins: [refus] }),
    )
    const wrapper = await monter()
    await wrapper.findAll(t('bon'))[1]!.trigger('click')
    await flushPromises()
    await wrapper.find(t('bon-utiliser')).trigger('click')
    await wrapper.find(t('bon-geste')).trigger('submit')
    await flushPromises()
    expect(wrapper.find(t('bon-geste')).text()).toContain(refus)
    await regler(wrapper, DatePicker, 'bon-jour', new Date(2026, 2, 10))
    const utilise = detail(1, 0, {
      statut: 'utilise',
      statut_libelle: 'Utilisé',
      utilisation: { date_soins: '2026-03-10', le: '2026-03-10T09:00:00Z', par: null },
      peut_annuler: false,
    })
    vi.mocked(api.utiliserBon).mockResolvedValue(utilise)
    vi.mocked(api.fetchBon).mockResolvedValue(utilise)
    await wrapper.find(t('bon-geste')).trigger('submit')
    await flushPromises()
    expect(api.utiliserBon).toHaveBeenLastCalledWith(1, '2026-03-10')
    expect(wrapper.find(t('bon-fiche')).text()).toContain('Utilisé le')
    expect(wrapper.find(t('bon-annuler')).exists()).toBe(false)
    vi.mocked(api.retirerUtilisation).mockResolvedValue(detail(1))
    await wrapper.find(t('bon-retirer')).trigger('click')
    await wrapper.find(t('bon-geste')).trigger('submit')
    await flushPromises()
    expect(api.retirerUtilisation).toHaveBeenCalledWith(1)
  })

  it('cancels a voucher with its reason, and prints it no more', async () => {
    const annule = detail(1, 1, {
      statut: 'annule',
      statut_libelle: 'Annulé',
      annulation: { motif: 'Agent parti', le: '2026-03-10T09:00:00Z', par: 'Mbuyi Anne' },
      peut_annuler: false,
    })
    vi.mocked(api.annulerBon).mockResolvedValue(annule)
    const wrapper = await monter()
    await wrapper.findAll(t('bon'))[1]!.trigger('click')
    await flushPromises()
    await wrapper.find(t('bon-annuler')).trigger('click')
    await wrapper.find(t('bon-motif')).setValue(' Agent parti ')
    vi.mocked(api.fetchBon).mockResolvedValue(annule)
    await wrapper.find(t('bon-geste')).trigger('submit')
    await flushPromises()
    expect(api.annulerBon).toHaveBeenCalledWith(1, 'Agent parti')
    expect(wrapper.find(t('bon-annule')).text()).toContain('Agent parti')
    expect(wrapper.find(t('bon-imprimer')).exists()).toBe(false)
    expect(wrapper.find(t('bon-sort')).exists()).toBe(false)
  })

  it('counts the vouchers to review and opens them', async () => {
    vi.mocked(api.fetchBonsARevoir).mockResolvedValue([{ id: 1, raison: 'Parti.' }])
    vi.mocked(api.fetchBon).mockResolvedValue(detail(1, 0, { a_revoir: 'Parti.' }))
    const wrapper = await monter()
    await wrapper.find(t('bons-voir-a-revoir')).trigger('click')
    await vi.waitFor(() =>
      expect(api.fetchBons).toHaveBeenLastCalledWith(
        expect.objectContaining({ statut: 'a_revoir', page: 1 }),
      ),
    )
    await flushPromises()
    expect(wrapper.find(t('bons-a-revoir')).exists()).toBe(false)
    await wrapper.findAll(t('bon'))[1]!.trigger('click')
    await flushPromises()
    expect(wrapper.find(t('bon-a-revoir')).text()).toContain('Parti.')
  })

  it('says that no voucher has the code', async () => {
    const texte = 'Aucun bon ne porte ce code.'
    vi.mocked(api.verifierCode).mockRejectedValue(new ApiError(400, 'x', { code: [texte] }))
    const wrapper = await monter()
    await wrapper.find(t('bons-verifier')).trigger('click')
    await wrapper.find(`${t('verifier-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(wrapper.find(t('verifier-refus')).text()).toBe(texte)
  })

  it('adds a care type and closes another', async () => {
    vi.mocked(api.creerTypeSoin).mockResolvedValue({ id: 3, nom: 'Kiné', propose: true })
    vi.mocked(api.corrigerTypeSoin).mockResolvedValue({ id: 1, nom: '', propose: false })
    const wrapper = await monter()
    await wrapper.find(t('bons-types')).trigger('click')
    await flushPromises()
    expect(wrapper.findAll(t('type-soin'))).toHaveLength(2)
    await wrapper.find(t('type-nom')).setValue('Kiné')
    await wrapper.find(`${t('types-dialog')} form`).trigger('submit')
    await flushPromises()
    expect(api.creerTypeSoin).toHaveBeenCalledWith('Kiné')
    wrapper.findAllComponents(ToggleSwitch)[0]!.vm.$emit('update:modelValue', false)
    await flushPromises()
    expect(api.corrigerTypeSoin).toHaveBeenCalledWith(1, { propose: false })
  })
})
