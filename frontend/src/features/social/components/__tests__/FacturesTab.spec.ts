import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/social/api/factures'
import type { Facture, Ligne } from '@/features/social/api/factures'
import * as prestatairesApi from '@/features/social/api/prestataires'
import type { Prestataire } from '@/features/social/api/prestataires'
import FacturesTab from '@/features/social/components/FacturesTab.vue'
import { ApiError, telecharger } from '@/shared/utils/http'

vi.mock('@/features/social/api/factures', async (original) => ({
  ...(await original<typeof api>()),
  fetchFactures: vi.fn<typeof api.fetchFactures>(),
  fetchFacture: vi.fn<typeof api.fetchFacture>(),
  fetchLignes: vi.fn<typeof api.fetchLignes>(),
  fetchControle: vi.fn<typeof api.fetchControle>(),
  creerFacture: vi.fn<typeof api.creerFacture>(),
  corrigerFacture: vi.fn<typeof api.corrigerFacture>(),
  annulerFacture: vi.fn<typeof api.annulerFacture>(),
  importerLignes: vi.fn<typeof api.importerLignes>(),
  ajouterLigne: vi.fn<typeof api.ajouterLigne>(),
  corrigerLigne: vi.fn<typeof api.corrigerLigne>(),
  soumettreFacture: vi.fn<typeof api.soumettreFacture>(),
  deciderLigne: vi.fn<typeof api.deciderLigne>(),
  fetchReleve: vi.fn<typeof api.fetchReleve>(),
  retirerLigne: vi.fn<typeof api.retirerLigne>(),
}))
vi.mock('@/features/social/api/prestataires', async (original) => ({
  ...(await original<typeof prestatairesApi>()),
  fetchPrestataires: vi.fn<typeof prestatairesApi.fetchPrestataires>(),
}))

vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof import('@/shared/utils/http')>()),
  telecharger: vi.fn<typeof telecharger>(),
}))

const facture = (extra: Partial<Facture> = {}): Facture => ({
  id: 5,
  prestataire: 1,
  prestataire_nom: 'Hôpital du Fleuve',
  numero: 'F-12',
  mois: '2026-11',
  date_facture: '2026-12-02',
  devise: 'USD',
  total_annonce: '50.00',
  etat: 'saisie',
  etat_libelle: 'En saisie',
  motif_annulation: '',
  fichier_nom: '',
  nombre: 1,
  somme: '45.00',
  auteur: 'Mbuyi Anne',
  modifiable: true,
  a_payer: null,
  quote_part: null,
  dernier_motif: null,
  peut_soumettre: true,
  ...extra,
})
const LIGNE: Ligne = {
  id: 9,
  rang: 1,
  numero_bon: '',
  patient: 'Kabongo Jean',
  date_soins: '2026-11-05',
  code: 'C001',
  libelle: 'Consultation',
  quantite: '2.00',
  prix_unitaire: '20.00',
  montant: '45.00',
  admis: null,
  motif_admis: '',
}
const CONTROLE: api.Controle = {
  count: 1,
  results: [
    {
      ...LIGNE,
      bon: null,
      retenu: '0.00',
      conteste: '45.00',
      anomalies: [
        { code: 'sans_bon', libelle: 'Sans bon', message: 'La ligne ne donne pas de numéro.' },
      ],
    },
  ],
  totaux: {
    somme: '45.00',
    a_payer: '0.00',
    conteste: '50.00',
    ecart_total: '5.00',
    lignes: 1,
    en_anomalie: 1,
  },
  anomalies: [{ code: 'sans_bon', libelle: 'Sans bon', nombre: 1 }],
  approbation: 'Montant contesté : 50,00 USD.',
}
const HDF = { id: 1, code: 'HDF', nom: 'Hôpital du Fleuve' } as Prestataire
const LECTURE = ['social.view_prestataire']
const ECRITURE = [
  ...LECTURE,
  'social.add_facturesoins',
  'social.change_facturesoins',
  'social.add_lignefacture',
  'social.change_lignefacture',
]

const t = (nom: string) => `[data-test=${nom}]`
const corps = <T extends Element = HTMLElement>(nom: string) =>
  document.body.querySelector<T>(t(nom))
const clic = async (nom: string) => {
  corps(nom)!.click()
  await flushPromises()
}
const envoyer = async (dialogue: string) => {
  corps(dialogue)!.querySelector('form')!.dispatchEvent(new Event('submit'))
  await flushPromises()
}
const ecrire = async (nom: string, valeur: string) => {
  const champ = corps<HTMLInputElement>(nom)!
  champ.value = valeur
  champ.dispatchEvent(new Event('input'))
  await flushPromises()
}

let monte: ReturnType<typeof mount> | undefined
async function monter(permissions = ECRITURE) {
  setActivePinia(createPinia())
  useAuthStore().user = { permissions } as never
  monte = mount(FacturesTab, {
    global: { plugins: [PrimeVue, ToastService] },
    attachTo: document.body,
  })
  await flushPromises()
  return monte
}
async function ouvrir(permissions = ECRITURE) {
  const w = await monter(permissions)
  await clic('facture')
  return w
}
const dans = (w: ReturnType<typeof mount>, composant: object, nom: string) =>
  w.findAllComponents(composant as typeof Select).find((c) => c.attributes('data-test') === nom) ??
  w
    .findAllComponents(composant as typeof Select)
    .find((c) => (c.element as HTMLElement).matches?.(t(nom)))!

beforeEach(() => {
  window.matchMedia = vi.fn<typeof window.matchMedia>().mockReturnValue({
    matches: false,
    addEventListener: () => {},
    removeEventListener: () => {},
  } as unknown as MediaQueryList)
  vi.mocked(api.fetchFactures).mockResolvedValue({ count: 1, results: [facture()] })
  vi.mocked(api.fetchFacture).mockResolvedValue(facture())
  vi.mocked(api.fetchLignes).mockResolvedValue({ count: 1, results: [LIGNE] })
  vi.mocked(api.fetchControle).mockResolvedValue(CONTROLE)
  vi.mocked(prestatairesApi.fetchPrestataires).mockResolvedValue([HDF])
})
afterEach(() => {
  monte?.unmount()
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('the invoices of the providers', () => {
  it('lists them and filters by state', async () => {
    const w = await monter()
    expect(w.text()).toContain('F-12')
    expect(w.text()).toContain('novembre 2026')
    dans(w, Select, 'factures-etat').vm.$emit('update:modelValue', 'annulee')
    await vi.waitFor(() =>
      expect(api.fetchFactures).toHaveBeenLastCalledWith(
        expect.objectContaining({ etat: 'annulee', page: 1 }),
      ),
    )
  })

  it('opens the invoice it is given', async () => {
    setActivePinia(createPinia())
    useAuthStore().user = { permissions: ECRITURE } as never
    monte = mount(FacturesTab, {
      props: { ouvrir: 7 },
      global: { plugins: [PrimeVue, ToastService] },
    })
    await flushPromises()
    expect(api.fetchFacture).toHaveBeenCalledWith(7)
  })

  it('says why the list is missing', async () => {
    vi.mocked(api.fetchFactures).mockRejectedValue(new ApiError(500, 'HTTP 500'))
    await monter()
    expect(corps('factures-erreur')).not.toBeNull()
  })

  it('shows what was written beside the sum of the lines', async () => {
    const w = await ouvrir()
    expect(corps('facture-ecart')!.textContent).toContain('5,00')
    expect(w.text()).toContain('Kabongo Jean')
    expect(corps('lignes-compte')!.textContent).toContain('1 ligne')
  })

  it('only reads for the Direction RH, and once cancelled', async () => {
    await ouvrir(LECTURE)
    for (const nom of ['facture-corriger', 'facture-importer', 'lignes-ajouter', 'ligne-retirer'])
      expect(corps(nom)).toBeNull()
    monte!.unmount()
    vi.mocked(api.fetchFacture).mockResolvedValue(
      facture({
        etat: 'annulee',
        modifiable: false,
        etat_libelle: 'Annulée',
        motif_annulation: 'Doublon',
      }),
    )
    const w = await ouvrir()
    expect(corps('lignes-ajouter')).toBeNull()
    expect(w.text()).toContain('Doublon')
  })

  it('creates one with its file, and opens it', async () => {
    const w = await monter()
    await clic('factures-nouvelle')
    dans(w, Select, 'facture-prestataire').vm.$emit('update:modelValue', 1)
    dans(w, DatePicker, 'facture-mois').vm.$emit('update:modelValue', new Date(2026, 10, 1))
    dans(w, DatePicker, 'facture-date').vm.$emit('update:modelValue', new Date(2026, 11, 2))
    dans(w, InputNumber, 'facture-total').vm.$emit('update:modelValue', 50)
    await ecrire('facture-numero', ' F-12 ')
    const fichier = new File(['x'], 'f.xlsx')
    const input = corps<HTMLInputElement>('facture-fichier')!
    Object.defineProperty(input, 'files', { value: [fichier] })
    input.dispatchEvent(new Event('change'))
    await flushPromises()

    vi.mocked(api.creerFacture).mockRejectedValueOnce(
      new ApiError(
        400,
        'HTTP 400',
        {},
        { nombre: 1, erreurs: [{ ligne: 3, colonne: 'Patient', message: 'Indiquez le patient.' }] },
      ),
    )
    await envoyer('facture-dialog')
    expect(corps('facture-erreurs')!.textContent).toContain('Indiquez le patient.')

    vi.mocked(api.creerFacture).mockResolvedValue(facture())
    await envoyer('facture-dialog')
    expect(api.creerFacture).toHaveBeenLastCalledWith(
      {
        prestataire: 1,
        numero: 'F-12',
        mois: '2026-11',
        date_facture: '2026-12-02',
        devise: 'USD',
        total_annonce: '50.00',
      },
      fichier,
    )
    expect(api.fetchFacture).toHaveBeenCalledWith(5)
  })

  it('keeps the amount of the provider, and says what the product gives', async () => {
    await ouvrir()
    await clic('ligne-corriger')
    expect(corps('ligne-calcul')!.textContent).toContain('40,00')
    vi.mocked(api.corrigerLigne).mockResolvedValue(LIGNE)
    await envoyer('ligne-dialog')
    expect(api.corrigerLigne).toHaveBeenCalledWith(
      9,
      expect.objectContaining({ montant: '45.00', quantite: '2.00', date_soins: '2026-11-05' }),
    )
  })

  it('puts the refusal of a line beside its field', async () => {
    await ouvrir()
    await clic('lignes-ajouter')
    vi.mocked(api.ajouterLigne).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { patient: ['Indiquez le patient.'] }, {}),
    )
    await envoyer('ligne-dialog')
    expect(corps('ligne-dialog')!.querySelector('.erreur')!.textContent).toContain('le patient')
  })

  it('withdraws a line after a confirmation', async () => {
    await ouvrir()
    await clic('ligne-retirer')
    expect(api.retirerLigne).not.toHaveBeenCalled()
    await clic('confirmer')
    expect(api.retirerLigne).toHaveBeenCalledWith(9)
  })

  it('warns before an import replaces the lines', async () => {
    await ouvrir()
    await clic('facture-importer')
    expect(corps('importer-remplace')).not.toBeNull()
    expect(corps<HTMLButtonElement>('importer-valider')!.disabled).toBe(true)
  })

  describe('the control', () => {
    const controler = async (permissions = ECRITURE) => {
      const w = await ouvrir(permissions)
      ;(corps('facture-vue')!.querySelectorAll('button')[1] as HTMLElement).click()
      await flushPromises()
      return w
    }

    it('gives the reasons and the totals, and reads one anomaly', async () => {
      const w = await controler()
      expect(corps('controle-raison')!.textContent).toContain('Sans bon.')
      expect(corps('controle-totaux')!.textContent).toContain('50,00')
      expect(corps('controle-ecart')!.textContent).toContain('dépasse')
      dans(w, Select, 'controle-anomalie').vm.$emit('update:modelValue', 'sans_bon')
      await flushPromises()
      expect(api.fetchControle).toHaveBeenLastCalledWith(5, { anomalie: 'sans_bon', page: 1 })
    })

    it('is read again once a line is corrected', async () => {
      const w = await controler()
      dans(w, Select, 'controle-anomalie').vm.$emit('update:modelValue', 'sans_bon')
      await flushPromises()
      vi.mocked(api.fetchControle).mockResolvedValue({
        ...CONTROLE,
        count: 0,
        results: [],
        totaux: { ...CONTROLE.totaux, ecart_total: '0.00', en_anomalie: 0 },
        anomalies: [],
      })
      await clic('controle-corriger')
      vi.mocked(api.corrigerLigne).mockResolvedValue(LIGNE)
      await envoyer('ligne-dialog')
      expect(corps('controle-accord')).not.toBeNull()
      expect(api.fetchControle).toHaveBeenLastCalledWith(5, { anomalie: null, page: 1 })
    })

    it('only reads for the Direction RH', async () => {
      await controler(LECTURE)
      expect(corps('controle-raison')).not.toBeNull()
      expect(corps('controle-corriger')).toBeNull()
    })
  })

  describe('the circuit', () => {
    it('records a decision with its reason', async () => {
      await ouvrir()
      await clic('ligne-decider')
      expect(corps('decision-retirer')).toBeNull()
      await ecrire('decision-motif', 'Séjour prolongé')
      vi.mocked(api.deciderLigne).mockResolvedValue(LIGNE)
      await envoyer('decision-dialog')
      expect(api.deciderLigne).toHaveBeenCalledWith(9, '45.00', 'Séjour prolongé')
    })

    it('goes back to the control', async () => {
      const decidee = { ...LIGNE, admis: '15.00', motif_admis: 'Prix convenu' }
      vi.mocked(api.fetchLignes).mockResolvedValue({ count: 1, results: [decidee] })
      await ouvrir()
      await clic('ligne-decider')
      await clic('decision-retirer')
      expect(api.deciderLigne).toHaveBeenCalledWith(9, null, '')
    })

    it('shows the amounts before the submission', async () => {
      await ouvrir()
      await clic('facture-soumettre')
      expect(corps('soumission-montant')!.textContent).toContain('0,00 USD à payer')
      expect(corps('soumission-approbation')!.textContent).toContain('contesté')
      expect(api.soumettreFacture).not.toHaveBeenCalled()
      await clic('confirmer')
      expect(api.soumettreFacture).toHaveBeenCalledWith(5)
    })

    it('says why it was rejected', async () => {
      vi.mocked(api.fetchFacture).mockResolvedValue(
        facture({ etat: 'rejetee', dernier_motif: 'Vérifiez la ligne 2', peut_soumettre: false }),
      )
      await ouvrir()
      expect(corps('facture-rejet')!.textContent).toContain('Vérifiez la ligne 2')
      expect(corps('facture-soumettre')).toBeNull()
    })

    it('gives the statement once validated and contested', async () => {
      const validee = { etat: 'validee', modifiable: false, peut_soumettre: false } as const
      vi.mocked(api.fetchFacture).mockResolvedValue(facture({ ...validee, a_payer: '50.00' }))
      await ouvrir()
      expect(corps('facture-releve')).toBeNull()
      monte!.unmount()
      vi.mocked(api.fetchFacture).mockResolvedValue(facture({ ...validee, a_payer: '40.00' }))
      vi.mocked(api.fetchReleve).mockResolvedValue({ nom: 'r.pdf', contenu: new Blob() } as never)
      await ouvrir()
      expect(corps('ligne-corriger')).toBeNull()
      await clic('facture-releve')
      expect(telecharger).toHaveBeenCalled()
    })
  })

  it('cancels with a reason', async () => {
    await ouvrir()
    await clic('facture-annuler')
    await ecrire('annuler-motif', 'Doublon')
    vi.mocked(api.annulerFacture).mockResolvedValue(facture({ etat: 'annulee' }))
    await envoyer('annuler-dialog')
    expect(api.annulerFacture).toHaveBeenCalledWith(5, 'Doublon')
  })
})
