import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/decomptes'
import type { Decompte, Estimation, PaieDecompte, Sortant } from '@/features/paie/api/decomptes'
import DecompteSaisi from '@/features/validations/components/DecompteSaisi.vue'
import { ApiError } from '@/shared/utils/http'

import DecomptesTable from '../DecomptesTable.vue'

vi.mock('@/features/paie/api/decomptes')

const decompte = (extra: Partial<Decompte> = {}): Decompte => ({
  jours_conge: 12,
  solde_conge: 12,
  motif_conge: '',
  lignes: [],
  statut: 'validee',
  statut_libelle: 'Validée',
  auteur: 'Ilunga Rose',
  motif_rejet: null,
  motif_annulation: '',
  ...extra,
})
const sortant = (agent: number, agent_nom: string, extra: Partial<Sortant> = {}): Sortant => ({
  id: null,
  agent,
  matricule: `M${agent}`,
  agent_nom,
  sortie: { date: '2026-12-10', motif: 'Démission', deces: false },
  prets_reste: '0.00',
  etat: 'a_preparer',
  etat_libelle: 'À préparer',
  decompte: null,
  mois: null,
  net: null,
  reste_du: null,
  provisoire: false,
  ...extra,
})
const LIGNES = [
  sortant(1, 'Banza Élise', { prets_reste: '2400.00' }),
  sortant(2, 'Dikembe Paul', {
    id: 20,
    etat: 'rejete',
    etat_libelle: 'Rejeté',
    decompte: decompte({
      statut: 'rejetee',
      motif_rejet: 'Indemnité à revoir.',
      lignes: [
        { rubrique: 7, libelle: 'Fin', nature: 'gain', montant: '780.00', motif: 'Décision' },
      ],
    }),
  }),
  sortant(3, 'Eale Jeanne', {
    id: 30,
    sortie: { date: '2026-11-30', motif: 'Décès', deces: true },
    etat: 'a_payer',
    etat_libelle: 'À payer',
    mois: '2026-12',
    decompte: decompte(),
  }),
  sortant(4, 'Fataki Marc', {
    id: 40,
    etat: 'paye',
    etat_libelle: 'Payé',
    mois: '2026-11',
    net: '0.00',
    reste_du: '57.90',
    decompte: decompte(),
  }),
  sortant(5, 'Goma Luc', { etat: 'ancienne', etat_libelle: 'Avant la première paie' }),
]
const element = {
  code: 'IND-CGE',
  libelle: 'Indemnité de congé non pris',
  nature: 'gain',
  montant: '360.00',
  du: null,
  au: null,
  jours: null,
  mensuel: '780.00',
  base: null,
  taux: null,
  quantite: '12.00',
  taux_unitaire: null,
  motif: '',
  decompte: true,
}
/** E5: 319.20 for the month, 360.00 of leave, a loan of 2 400. */
const paie = (extra: Partial<PaieDecompte> = {}): PaieDecompte => ({
  mois: '2026-12',
  payee: false,
  jours_service: 8,
  jours_dus: 8,
  elements: [element],
  rappels: [],
  trop_percu: null,
  rattrapages: [],
  prets: [
    {
      pret: 1,
      libelle: 'Prêt',
      total: '2400.00',
      du: '2400.00',
      montant: '679.20',
      reste: '1720.80',
      suspendu: false,
      reduite: true,
      solde: true,
    },
  ],
  decompte: { sortie: '2026-12-10', reste_du: '1720.80' },
  net: '0.00',
  problemes: [],
  ...extra,
})
const estimation = (extra: Partial<PaieDecompte> = {}): Estimation => ({
  proposition: { solde: 12, deja_payes: 0, jours: 12 },
  paie: paie(extra),
})

async function monter(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', 'paie.view_decomptefinal', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
  vi.mocked(api.fetchDecomptes).mockResolvedValue({
    prochain_mois: '2026-12',
    etats: [
      { code: 'a_preparer', libelle: 'À préparer' },
      { code: 'a_payer', libelle: 'À payer' },
      { code: 'annule', libelle: 'Annulé' },
      { code: 'ancienne', libelle: 'Avant la première paie' },
    ],
    rubriques: [
      { id: 7, code: 'IND-FIN', libelle: 'Indemnité de fin de service', nature: 'gain' },
      { id: 8, code: 'AVA', libelle: 'Avance sur salaire', nature: 'retenue' },
    ],
    lignes: LIGNES,
  })
  vi.mocked(api.estimerDecompte).mockResolvedValue(estimation())
  vi.mocked(api.fetchDecompte).mockResolvedValue({
    paie: paie({ jours_service: 0, prets: [], net: '360.00', decompte: null }),
    ayants_droit: [{ lien: 'Épouse', id: 1, nom: 'Mbuyi Anne', date_naissance: '1990-01-01' }],
  })
  const wrapper = mount(DecomptesTable, {
    global: {
      plugins: [PrimeVue, ToastService],
      stubs: { teleport: true, RouterLink: RouterLinkStub },
    },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}
const SAISIR = 'paie.saisir_decomptes'
type Wrapper = Awaited<ReturnType<typeof monter>>

const nombre = (w: Wrapper, nom: string, valeur: number) =>
  w
    .findAllComponents(InputNumber)
    .find((c) => c.attributes('data-test') === nom)!
    .vm.$emit('update:modelValue', valeur)
const preparer = async (w: Wrapper, n: number) => {
  await w.findAll('[data-test="decompte-preparer"]')[n]!.trigger('click')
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

describe('Paie › Décomptes finals', () => {
  it('lists the exits and the décomptes, read only for who does not enter them', async () => {
    const wrapper = await monter()
    const table = () => wrapper.get('[data-test="decomptes"]').text()
    expect(table()).toContain('Banza Élise')
    expect(table()).toContain('« Indemnité à revoir. »')
    expect(table()).toMatch(/doit encore 57,90/)
    expect(table()).not.toContain('Goma')
    expect(wrapper.get('[data-test="decomptes-a-preparer"]').text()).toContain(
      '1 agent parti attend un décompte final.',
    )
    for (const nom of ['decompte-preparer', 'decompte-completer'])
      expect(wrapper.find(`[data-test="${nom}"]`).exists()).toBe(false)
    wrapper.getComponent(Select).vm.$emit('update:modelValue', 'ancienne')
    await flushPromises()
    expect(table()).toContain('Goma')
    expect(table()).not.toContain('Banza')
  })

  it('proposes the balance and estimates the pay', async () => {
    const wrapper = await monter(SAISIR)
    await preparer(wrapper, 0)
    expect(api.estimerDecompte).toHaveBeenCalledWith(1, undefined)
    const dialog = wrapper.get('[data-test="decompte-dialog"]')
    expect(dialog.get('[data-test="decompte-propose"]').text()).toContain('12 jours')
    expect(dialog.get('[data-test="decompte-mois"]').text()).toMatch(/319,20/)
    const lignes = dialog.findAll('[data-test="decompte-ligne"]').map((l) => l.text())
    expect(lignes[0]).toMatch(/12 jours, sur 780,00 par mois\s*360,00/)
    expect(lignes[1]).toMatch(/il reste 1.720,80 USD\s*−679,20/)
    expect(dialog.get('[data-test="decompte-net"]').text()).toContain('0,00')
    expect(dialog.get('[data-test="decompte-reste"]').text()).toMatch(/1.720,80 USD/)
  })

  it('estimates again on a change, then submits, and shows why it is refused', async () => {
    vi.useFakeTimers()
    try {
      const wrapper = await monter(SAISIR)
      await preparer(wrapper, 0)
      const dialog = wrapper.get('[data-test="decompte-dialog"]')
      expect(dialog.find('[data-test="decompte-motif"]').exists()).toBe(false)
      nombre(wrapper, 'decompte-jours', 10)
      await flushPromises()
      await dialog.get('[data-test="decompte-motif"]').setValue(' Deux jours déjà pris ')
      await dialog.get('[data-test="decompte-ajouter"]').trigger('click')
      vi.advanceTimersByTime(500)
      // A line half filled is not estimated.
      expect(api.estimerDecompte).toHaveBeenCalledTimes(1)
      dialog.getComponent(Select).vm.$emit('update:modelValue', 7)
      nombre(wrapper, 'decompte-montant', 780)
      await dialog.get('[data-test="decompte-raison"]').setValue('Décision 15')
      await flushPromises()
      vi.advanceTimersByTime(500)
      await flushPromises()
      const valeurs = {
        jours_conge: 10,
        motif_conge: 'Deux jours déjà pris',
        lignes: [{ rubrique: 7, montant: 780, motif: 'Décision 15' }],
      }
      expect(api.estimerDecompte).toHaveBeenLastCalledWith(1, valeurs)

      vi.mocked(api.saisirDecompte).mockRejectedValueOnce(
        new ApiError(400, 'Refusé', { 'lignes.0.montant': ['Montant refusé.'] }),
      )
      await dialog.get('form').trigger('submit')
      await flushPromises()
      expect(dialog.text()).toContain('Montant refusé.')
      vi.mocked(api.saisirDecompte).mockResolvedValueOnce({ id: 9 })
      await dialog.get('form').trigger('submit')
      await flushPromises()
      expect(api.saisirDecompte).toHaveBeenLastCalledWith({ agent: 1, ...valeurs })
      expect(api.fetchDecomptes).toHaveBeenCalledTimes(2)
    } finally {
      vi.useRealTimers()
    }
  })

  it('corrects a rejected one, or withdraws it', async () => {
    const wrapper = await monter(SAISIR)
    await preparer(wrapper, 1)
    const dialog = wrapper.get('[data-test="decompte-dialog"]')
    expect(dialog.text()).toContain('Indemnité à revoir.')
    vi.mocked(api.corrigerDecompte).mockResolvedValue({ id: 20 })
    await dialog.get('form').trigger('submit')
    await flushPromises()
    expect(api.corrigerDecompte).toHaveBeenCalledWith(20, {
      jours_conge: 12,
      motif_conge: '',
      lignes: [{ rubrique: 7, montant: 780, motif: 'Décision' }],
    })
    await preparer(wrapper, 1)
    vi.mocked(api.retirerDecompte).mockResolvedValue()
    await wrapper.get('[data-test="decompte-retirer"]').trigger('click')
    await flushPromises()
    expect(api.retirerDecompte).toHaveBeenCalledWith(20)
  })

  it('shows the heirs and cancels one not paid', async () => {
    const wrapper = await monter(SAISIR)
    await wrapper.get('[data-test="decompte-voir"]').trigger('click')
    await flushPromises()
    const detail = wrapper.get('[data-test="decompte-detail"]')
    expect(detail.text()).toContain('Mbuyi Anne (épouse)')
    expect(detail.find('[data-test="decompte-mois"]').exists()).toBe(false)
    await detail.get('[data-test="decompte-annuler"]').trigger('click')
    await detail.get('[data-test="annulation-motif"]').setValue('Sortie reportée')
    vi.mocked(api.annulerDecompte).mockResolvedValue()
    await detail.get('[data-test="decompte-annulation"]').trigger('submit')
    await flushPromises()
    expect(api.annulerDecompte).toHaveBeenCalledWith(30, 'Sortie reportée')
  })

  it('completes one that is paid', async () => {
    const wrapper = await monter(SAISIR)
    expect(wrapper.findAll('[data-test="decompte-completer"]')).toHaveLength(1)
    await wrapper.get('[data-test="decompte-completer"]').trigger('click')
    await flushPromises()
    expect(api.estimerDecompte).toHaveBeenCalledWith(4, undefined)
  })

  it('tells what is missing in place of the amounts', async () => {
    const wrapper = await monter(SAISIR)
    vi.mocked(api.estimerDecompte).mockResolvedValue(
      estimation({ net: null, problemes: ['Aucun barème.'] }),
    )
    await preparer(wrapper, 0)
    expect(wrapper.get('[data-test="decompte-problemes"]').text()).toBe('Aucun barème.')
    expect(wrapper.find('[data-test="decompte-net"]').exists()).toBe(false)
  })

  it('shows what « Validations » asks to validate', () => {
    const wrapper = mount(DecompteSaisi, {
      props: {
        decompte: {
          jours_conge: 2.5,
          solde_conge: 12,
          motif_conge: 'Déjà pris en partie',
          lignes: [
            {
              rubrique: 8,
              libelle: 'Avance',
              nature: 'retenue',
              montant: '50.00',
              motif: 'Reçu 4',
            },
          ],
          sortie: '2026-11-30',
          dernier_net: { net: '1021.80', mois: '2026-11' },
        },
      },
    })
    expect(wrapper.text()).toContain('2,5 jours')
    expect(wrapper.text()).toContain('Avance (retenue)')
    expect(wrapper.text()).toContain('30/11/2026')
  })
})
