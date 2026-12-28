import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import SelectButton from 'primevue/selectbutton'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/prets'
import type { ChangementPret, Pret } from '@/features/paie/api/prets'
import { ApiError } from '@/shared/utils/http'

import PretsTable from '../PretsTable.vue'

vi.mock('@/features/paie/api/prets')

const pret = (id: number, agent_nom: string, extra: Partial<Pret> = {}): Pret => ({
  id,
  agent: id,
  matricule: `M${id}`,
  agent_nom,
  hors_service: false,
  agent_statut: 'En service',
  nature: 'pret',
  nature_libelle: 'Prêt',
  montant: '1200.00',
  premier_mois: '2026-10',
  nombre_mois: 12,
  mensualite: '100.00',
  banque: null,
  banque_libelle: null,
  cause: null,
  cause_libelle: null,
  reference: '',
  courrier: null,
  motif: 'Décision 14',
  statut: 'validee',
  statut_libelle: 'Validée',
  auteur: 'Ilunga Rose',
  motif_rejet: null,
  etat: 'en_cours',
  etat_libelle: 'En cours',
  retenu: '200.00',
  rembourse: '0.00',
  reste: '1000.00',
  abandonne: null,
  fin_prevue: '2027-09',
  changements: [],
  ...extra,
})
const changement = (extra: Partial<ChangementPret> = {}): ChangementPret => ({
  id: 70,
  genre: 'suspension',
  genre_libelle: 'Suspension',
  premier_mois: '2026-12',
  nombre_mois: 2,
  montant: null,
  recu_le: null,
  motif: 'Maladie',
  statut: 'validee',
  statut_libelle: 'Validée',
  auteur: 'Ilunga Rose',
  motif_rejet: null,
  ...extra,
})
const rejete = {
  statut: 'rejetee',
  statut_libelle: 'Rejetée',
  motif_rejet: 'Montant à revoir.',
} as const
const PRETS = [
  pret(1, 'Banza Élise', { changements: [changement()] }),
  pret(2, 'Dikembe Paul', { ...rejete, etat: 'rejete', etat_libelle: 'À corriger' }),
  pret(3, 'Eale Jeanne', {
    hors_service: true,
    agent_statut: 'Licencié',
    reste: '250.00',
    changements: [changement({ id: 71, ...rejete })],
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
    permissions: ['accounts.access_paie', 'paie.view_pret', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function monter(...permissions: string[]) {
  signIn(...permissions)
  vi.mocked(api.fetchPrets).mockResolvedValue({
    prochain_mois: '2026-12',
    etats: [
      { code: 'en_cours', libelle: 'En cours' },
      { code: 'rejete', libelle: 'À corriger' },
      { code: 'solde', libelle: 'Soldé' },
    ],
    prets: PRETS,
    agents: [
      {
        id: 1,
        matricule: 'M1',
        nom: 'Banza Élise',
        dernier_net: { net: '800.00', mois: '2026-11' },
        decede: false,
      },
      { id: 4, matricule: 'M4', nom: 'Fataki Marc', dernier_net: null, decede: false },
      { id: 5, matricule: 'M5', nom: 'Gizenga Luc', dernier_net: null, decede: true },
    ],
    banques: [
      { id: 2, libelle: 'B2 — Banque B2' },
      { id: 3, libelle: 'B3 — Banque B3' },
    ],
    causes: [
      { code: 'changement_banque', libelle: 'Changement de banque' },
      { code: 'deces', libelle: 'Décès' },
    ],
  })
  vi.mocked(api.fetchRetenues).mockResolvedValue({
    retenues: [
      { mois: '2026-10', montant: '100.00', reste: '1100.00', provisoire: false },
      { mois: '2026-11', montant: '100.00', reste: '1000.00', provisoire: true },
    ],
  })
  const wrapper = mount(PretsTable, {
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: { teleport: true, RouterLink: RouterLinkStub },
    },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}
const SAISIR = 'paie.saisir_prets'
type Wrapper = Awaited<ReturnType<typeof monter>>

const nombre = (w: Wrapper, nom: string, valeur: number) =>
  w
    .findAllComponents(InputNumber)
    .find((c) => c.attributes('data-test') === nom)!
    .vm.$emit('update:modelValue', valeur)

const voir = async (w: Wrapper, n: number) => {
  await w.findAll('[data-test="pret-voir"]')[n]!.trigger('click')
  await flushPromises()
}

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

describe('Paie › Prêts et avances', () => {
  it('lists, totals and filters the loans, read only for who does not enter them', async () => {
    const wrapper = await monter()
    const table = () => wrapper.get('[data-test="prets"]').text()
    expect(table()).toContain("12 mois à partir d'octobre 2026")
    expect(table()).toContain('fin prévue : septembre 2027')
    expect(table()).toContain('« Montant à revoir. »')
    // The rejected one is not owed yet.
    expect(wrapper.get('[data-test="prets-reste"]').text()).toMatch(/1.250,00 USD/)
    expect(wrapper.get('[data-test="prets-hors-service"]').text()).toContain(
      'Eale Jeanne (licencié)',
    )
    for (const nom of ['prets-ajouter', 'pret-corriger'])
      expect(wrapper.find(`[data-test="${nom}"]`).exists()).toBe(false)

    const filtre = wrapper.getComponent(Select)
    expect(filtre.props('options')).toEqual([
      { value: 'en_cours', label: 'En cours (2)' },
      { value: 'rejete', label: 'À corriger (1)' },
    ])
    filtre.vm.$emit('update:modelValue', 'en_cours')
    await wrapper.get('[data-test="prets-recherche"]').setValue('elise')
    expect(table()).toContain('Banza')
    expect(table()).not.toContain('Dikembe')
    expect(table()).not.toContain('Eale')
  })

  it('shows the instalments and the changes', async () => {
    const wrapper = await monter()
    await voir(wrapper, 0)
    expect(api.fetchRetenues).toHaveBeenCalledWith(1)
    const detail = wrapper.get('[data-test="pret-detail"]').text()
    expect(detail).toContain('novembre 2026 (clôture en validation)')
    expect(detail).toContain('Suspension : de décembre 2026 à janvier 2027')
    expect(wrapper.find('[data-test="pret-changer"]').exists()).toBe(false)
  })

  it('enters a loan with its instalment, and shows why it is refused', async () => {
    const wrapper = await monter(SAISIR)
    await wrapper.get('[data-test="prets-ajouter"]').trigger('click')
    const dialog = wrapper.get('[data-test="pret-dialog"]')
    dialog.getComponent(Select).vm.$emit('update:modelValue', 1)
    dialog.getComponent(SelectButton).vm.$emit('update:modelValue', 'avance')
    nombre(wrapper, 'pret-montant', 1000)
    nombre(wrapper, 'pret-mois', 3)
    await dialog.get('[data-test="pret-motif"]').setValue(' Décision 15 ')
    expect(wrapper.get('[data-test="pret-dernier-net"]').text()).toMatch(
      /novembre 2026 :\s*800,00 USD.*100,00 USD par mois/s,
    )
    expect(wrapper.get('[data-test="pret-mensualite"]').text()).toMatch(
      /333,34 USD par mois, jusqu'à février 2027/,
    )
    vi.mocked(api.saisirPret).mockRejectedValueOnce(
      new ApiError(400, 'Refusé', { premier_mois: ['Ce mois est clôturé.'] }),
    )
    await dialog.get('form').trigger('submit')
    await flushPromises()
    expect(dialog.text()).toContain('Ce mois est clôturé.')

    vi.mocked(api.saisirPret).mockResolvedValueOnce({ id: 9 })
    await dialog.get('form').trigger('submit')
    await flushPromises()
    expect(api.saisirPret).toHaveBeenLastCalledWith({
      agent: 1,
      nature: 'avance',
      montant: 1000,
      premier_mois: '2026-12',
      nombre_mois: 3,
      motif: 'Décision 15',
    })
    expect(api.fetchPrets).toHaveBeenCalledTimes(2)
    expect(wrapper.find('[data-test="pret-dialog"]').exists()).toBe(false)
  })

  it("enters a bank's loan after a death, with its letter and no months", async () => {
    const wrapper = await monter(SAISIR)
    await wrapper.get('[data-test="prets-ajouter"]').trigger('click')
    const dialog = wrapper.get('[data-test="pret-dialog"]')
    const [nature] = dialog.findAllComponents(SelectButton)
    nature!.vm.$emit('update:modelValue', 'pret_bancaire')
    await flushPromises()
    const cause = dialog.findAllComponents(SelectButton)[1]!
    cause.vm.$emit('update:modelValue', 'deces')
    await flushPromises()
    const [agent, banque] = dialog.findAllComponents(Select)
    expect((agent!.props('options') as { id: number }[]).map((a) => a.id)).toEqual([5])
    agent!.vm.$emit('update:modelValue', 5)
    banque!.vm.$emit('update:modelValue', 3)
    nombre(wrapper, 'pret-montant', 500)
    expect(dialog.find('[data-test="pret-mois"]').exists()).toBe(false)
    expect(dialog.text()).toContain('retenu avec le décompte final')
    await dialog.get('[data-test="pret-reference"]').setValue(' PR-7 ')
    const lettre = new File(['%PDF-1.4'], 'courrier.pdf', { type: 'application/pdf' })
    const input = dialog.get('[data-test="pret-courrier"]')
    Object.defineProperty(input.element, 'files', { value: [lettre] })
    await input.trigger('change')
    await dialog.get('[data-test="pret-motif"]').setValue('Courrier de la banque B3')
    vi.mocked(api.saisirPret).mockResolvedValueOnce({ id: 9 })
    await dialog.get('form').trigger('submit')
    await flushPromises()
    expect(api.saisirPret).toHaveBeenLastCalledWith({
      agent: 5,
      nature: 'pret_bancaire',
      montant: 500,
      premier_mois: null,
      nombre_mois: null,
      motif: 'Courrier de la banque B3',
      banque: 3,
      cause: 'deces',
      reference: 'PR-7',
      courrier: lettre,
    })
  })

  it("shows the bank of a bank's loan and its letter", async () => {
    vi.mocked(api.courrierUrl).mockReturnValue('/api/paie/prets/1/courrier/')
    PRETS[0] = pret(1, 'Banza Élise', {
      nature: 'pret_bancaire',
      nature_libelle: 'Prêt bancaire',
      banque: 2,
      banque_libelle: 'B2 — Banque B2',
      cause: 'changement_banque',
      cause_libelle: 'Changement de banque',
      reference: 'PR-1',
      courrier: 'courrier.pdf',
    })
    try {
      const wrapper = await monter()
      expect(wrapper.get('[data-test="pret-banque-ligne"]').text()).toBe(
        'B2 — Banque B2, changement de banque',
      )
      await voir(wrapper, 0)
      expect(wrapper.get('[data-test="pret-banque"]').text()).toContain('référence PR-1')
      expect(wrapper.get('[data-test="pret-courrier-lien"]').attributes('href')).toBe(
        '/api/paie/prets/1/courrier/',
      )
    } finally {
      PRETS[0] = pret(1, 'Banza Élise', { changements: [changement()] })
    }
  })

  it('corrects a rejected loan, or withdraws it', async () => {
    const wrapper = await monter(SAISIR)
    const ouvrir = () => wrapper.get('[data-test="pret-corriger"]').trigger('click')
    await ouvrir()
    expect(wrapper.get('[data-test="pret-dialog"]').text()).toContain('Montant à revoir.')
    expect(wrapper.find('[data-test="pret-agent"]').exists()).toBe(false)
    nombre(wrapper, 'pret-montant', 900)
    vi.mocked(api.corrigerPret).mockResolvedValue({ id: 2 })
    await wrapper.get('[data-test="pret-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.corrigerPret).toHaveBeenCalledWith(2, {
      nature: 'pret',
      montant: 900,
      premier_mois: '2026-10',
      nombre_mois: 12,
      motif: 'Décision 14',
    })
    await ouvrir()
    vi.mocked(api.retirerPret).mockResolvedValue()
    await wrapper.get('[data-test="pret-retirer"]').trigger('click')
    await flushPromises()
    expect(api.retirerPret).toHaveBeenCalledWith(2)
  })

  it('suspends a loan, or records a repayment, with only the values of the kind', async () => {
    const wrapper = await monter(SAISIR)
    const ouvrir = async () => {
      await voir(wrapper, 0)
      await wrapper.get('[data-test="pret-changer"]').trigger('click')
    }
    const soumettre = async () => {
      await wrapper.get('[data-test="changement-motif"]').setValue('Décision 16')
      await wrapper.get('[data-test="changement-dialog"] form').trigger('submit')
      await flushPromises()
    }
    vi.mocked(api.changerPret).mockResolvedValue({ id: 72 })
    await ouvrir()
    nombre(wrapper, 'changement-mois', 2)
    await flushPromises()
    expect(wrapper.get('[data-test="reprise"]').text()).toContain('reprend en février 2027')
    await soumettre()
    expect(api.changerPret).toHaveBeenLastCalledWith(1, {
      genre: 'suspension',
      premier_mois: '2026-12',
      nombre_mois: 2,
      motif: 'Décision 16',
    })
    await ouvrir()
    wrapper
      .get('[data-test="changement-dialog"]')
      .getComponent(Select)
      .vm.$emit('update:modelValue', 'remboursement')
    await flushPromises()
    nombre(wrapper, 'changement-montant', 300)
    await soumettre()
    expect(api.changerPret).toHaveBeenLastCalledWith(1, {
      genre: 'remboursement',
      montant: 300,
      recu_le: expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/),
      motif: 'Décision 16',
    })
  })

  it('corrects or withdraws a rejected change, and takes no other meanwhile', async () => {
    const wrapper = await monter(SAISIR)
    expect(wrapper.get('[data-test="pret-changement-ouvert"]').text()).toContain('à corriger')
    await voir(wrapper, 1)
    expect(wrapper.find('[data-test="pret-changer"]').exists()).toBe(false)
    await wrapper.get('[data-test="changement-corriger"]').trigger('click')
    vi.mocked(api.corrigerChangement).mockResolvedValue({ id: 71 })
    await wrapper.get('[data-test="changement-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.corrigerChangement).toHaveBeenCalledWith(71, {
      genre: 'suspension',
      premier_mois: '2026-12',
      nombre_mois: 2,
      motif: 'Maladie',
    })
    await voir(wrapper, 1)
    await wrapper.get('[data-test="changement-corriger"]').trigger('click')
    vi.mocked(api.retirerChangement).mockResolvedValue()
    await wrapper.get('[data-test="changement-retirer"]').trigger('click')
    await flushPromises()
    expect(api.retirerChangement).toHaveBeenCalledWith(71)
  })
})
