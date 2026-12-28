import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import InputNumber from 'primevue/inputnumber'
import RadioButton from 'primevue/radiobutton'
import Select from 'primevue/select'
import SelectButton from 'primevue/selectbutton'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as prestataires from '@/features/social/api/prestataires'
import type { Prestataire } from '@/features/social/api/prestataires'
import * as api from '@/features/social/api/tarifs'
import type { Acte, Apercu, Grille, GrilleDetail } from '@/features/social/api/tarifs'
import SocialView from '@/features/social/views/SocialView.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/social/api/prestataires', async (original) => ({
  ...(await original<typeof prestataires>()),
  fetchPrestataires: vi.fn<typeof prestataires.fetchPrestataires>(),
}))
vi.mock('@/features/social/api/tarifs', async (original) => ({
  ...(await original<typeof api>()),
  fetchGrilles: vi.fn<typeof api.fetchGrilles>(),
  fetchGrille: vi.fn<typeof api.fetchGrille>(),
  fetchActes: vi.fn<typeof api.fetchActes>(),
  fetchEcarts: vi.fn<typeof api.fetchEcarts>(),
  creerGrille: vi.fn<typeof api.creerGrille>(),
  voirFichier: vi.fn<typeof api.voirFichier>(),
  importerGrille: vi.fn<typeof api.importerGrille>(),
  changerDate: vi.fn<typeof api.changerDate>(),
  annulerGrille: vi.fn<typeof api.annulerGrille>(),
  creerActe: vi.fn<typeof api.creerActe>(),
  corrigerActe: vi.fn<typeof api.corrigerActe>(),
  retirerActe: vi.fn<typeof api.retirerActe>(),
}))

const HDF = {
  id: 1,
  type: 'hopital',
  type_libelle: 'Hôpital',
  code: 'HDF',
  nom: 'Hôpital du Fleuve',
  adresse: '',
  ville: 'Kinshasa',
  contact: '',
  telephone: '',
  courriel: '',
  etat: 'aucune',
  etat_libelle: 'Aucune',
  conventions: [],
} as Prestataire

const grille = (id: number, extra: Partial<Grille>): GrilleDetail => ({
  id,
  prestataire: 1,
  date_effet: '2026-01-01',
  fin: null,
  en_vigueur: false,
  etat: 'en_usage',
  etat_libelle: 'En usage',
  origine: 'import',
  origine_libelle: 'Fichier Excel',
  fichier_nom: 'hdf.xlsx',
  nombre: 2,
  auteur: 'Marie Social',
  date_creation: '2026-01-02T08:00:00Z',
  categories: ['Consultations', 'Laboratoire'],
  ...extra,
})
const GRILLES = [
  grille(13, { date_effet: '2027-01-01' }),
  grille(12, { date_effet: '2026-07-01', fin: '2026-12-31', en_vigueur: true }),
  grille(11, { date_effet: '2026-07-01', etat: 'remplacee', etat_libelle: 'Remplacée' }),
  grille(10, { fin: '2026-06-30' }),
]
const acte = (id: number, extra: Partial<Acte>): Acte => ({
  id,
  grille: 12,
  code: `C0${id}`,
  libelle: `Acte ${id}`,
  categorie: 'Consultations',
  prix: '25.00',
  devise: 'USD',
  ...extra,
})
const ACTES = [acte(1, {}), acte(2, { prix: '15000.00', devise: 'CDF', categorie: '' })]
const compare = (code: string, prix: string, devise: 'USD' | 'CDF' = 'USD') => ({
  code,
  libelle: `Acte ${code}`,
  categorie: '',
  prix,
  devise,
})
const APERCU: Apercu = {
  nombre: 3,
  remplace: false,
  empreinte: 'abc',
  reference: '2026-01-01',
  ajoutes: [compare('E01', '60.00')],
  retires: [compare('L01', '15000.00', 'CDF')],
  prix: [
    {
      ...compare('X01', '7.00'),
      prix_avant: '15000.00',
      devise_avant: 'CDF',
      ecart: null,
      pourcentage: null,
    },
    {
      ...compare('C01', '25.00'),
      prix_avant: '20.00',
      devise_avant: 'USD',
      ecart: '5.00',
      pourcentage: '25.0',
    },
  ],
  textes: [],
  inchanges: 1,
}

const ECRIRE = ['grilletarifaire', 'tarif'].flatMap((m) => [
  `social.add_${m}`,
  `social.change_${m}`,
])
const t = (nom: string) => `[data-test="${nom}"]`
// jsdom leaves the no-break spaces of the amounts.
const texte = (s: string) => s.replace(/\s+/g, ' ').trim()

async function monter(permissions: string[] = ECRIRE) {
  useAuthStore().user = {
    id: 1,
    username: 'social',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Social'],
    permissions: ['accounts.access_social', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
  const wrapper = mount(SocialView, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  // From the provider's card (D21).
  await wrapper.get(t('prestataire')).trigger('click')
  await wrapper.get(t('fiche-tarifs')).trigger('click')
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof monter>>

const select = (w: Wrapper, test: string) =>
  w.findAllComponents(Select).find((s) => s.attributes('data-test') === test)!
const clic = async (w: Wrapper, test: string) => {
  await w.get(t(test)).trigger('click')
  await flushPromises()
}
const nouvelle = async (w: Wrapper, jour = new Date(2026, 6, 1)) => {
  await clic(w, 'tarifs-nouvelle')
  const champ = w
    .findAllComponents(DatePicker)
    .find((d) => d.attributes('data-test') === 'nouvelle-date')!
  champ.vm.$emit('update:modelValue', jour)
  await flushPromises()
}
const joindre = async (w: Wrapper) => {
  const input = w.get(t('nouvelle-fichier'))
  Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'hdf.xlsx')] })
  await input.trigger('change')
}
const valider = async (w: Wrapper) => {
  await w.get(`${t('nouvelle-dialog')} form`).trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.mocked(prestataires.fetchPrestataires).mockResolvedValue([HDF])
  vi.mocked(api.fetchGrilles).mockResolvedValue(GRILLES)
  vi.mocked(api.fetchGrille).mockImplementation(
    async (id) => GRILLES.find((g) => g.id === id) ?? grille(id, {}),
  )
  vi.mocked(api.fetchActes).mockResolvedValue({ count: 2, results: ACTES })
  vi.mocked(api.fetchEcarts).mockResolvedValue(APERCU)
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

describe('Social › Tarifs', () => {
  it('opens the version in force, from the card of the provider', async () => {
    const w = await monter()
    expect(api.fetchGrilles).toHaveBeenCalledWith(1)
    expect(api.fetchGrille).toHaveBeenCalledWith(12)
    const entete = texte(w.get(t('tarifs-entete')).text())
    expect(entete).toContain('Du 01/07/2026 au 31/12/2026')
    expect(entete).toContain('En vigueur')
    expect(entete).toContain('2 actes. Fichier Excel « hdf.xlsx », par Marie Social, le 02/01/2026')
    expect(texte(w.get(t('actes')).text())).toContain('15 000,00 CDF')
    expect(
      (select(w, 'tarifs-version').props('options') as { label: string }[]).map((o) => o.label),
    ).toEqual([
      'À partir du 01/01/2027 — À venir',
      'À partir du 01/07/2026 — En vigueur',
      'À partir du 01/07/2026 — Remplacée',
      'À partir du 01/01/2026 — Passée',
    ])
  })

  it('shows its empty and error states', async () => {
    vi.mocked(api.fetchGrilles).mockResolvedValue([])
    let w = await monter()
    expect(w.get(t('tarifs-aucune')).text()).toContain('Aucune grille')
    expect(w.find(t('tarifs-nouvelle')).exists()).toBe(true)
    w.unmount()
    vi.mocked(api.fetchGrilles).mockRejectedValue(new ApiError(500, 'Panne'))
    w = await monter()
    expect(w.get(t('tarifs-erreur')).text()).toContain('Panne')
    w.unmount()
    vi.mocked(api.fetchGrilles).mockResolvedValue(GRILLES)
    vi.mocked(api.fetchActes).mockResolvedValue({ count: 0, results: [] })
    w = await monter()
    expect(w.get(t('actes-vide')).text()).toBe('Aucun acte dans cette version.')
  })

  it('filters the acts on the server', async () => {
    const w = await monter()
    select(w, 'actes-categorie').vm.$emit('update:modelValue', 'Laboratoire')
    await vi.waitFor(() =>
      expect(api.fetchActes).toHaveBeenLastCalledWith(12, {
        q: '',
        categorie: 'Laboratoire',
        page: 1,
      }),
    )
  })

  it('lets a reader read and download, and a version set aside be read only', async () => {
    let w = await monter([])
    for (const bouton of ['tarifs-nouvelle', 'tarifs-date', 'tarifs-annuler', 'actes-ajouter']) {
      expect(w.find(t(bouton)).exists()).toBe(false)
    }
    expect(w.find(t('acte-corriger')).exists()).toBe(false)
    expect(w.find(t('tarifs-excel')).exists()).toBe(true)
    w.unmount()
    w = await monter()
    select(w, 'tarifs-version').vm.$emit('update:modelValue', 11)
    await flushPromises()
    expect(w.find(t('tarifs-nouvelle')).exists()).toBe(true)
    expect(w.find(t('tarifs-date')).exists()).toBe(false)
    expect(w.find(t('acte-corriger')).exists()).toBe(false)
  })

  it('compares a version with the one before', async () => {
    const w = await monter()
    w.findComponent(SelectButton).vm.$emit('update:modelValue', 'changements')
    await flushPromises()
    expect(api.fetchEcarts).toHaveBeenCalledWith(12)
    expect(w.get(t('ecarts-resume')).text()).toBe(
      'Par rapport à la version du 01/01/2026 : 2 prix changés, 1 acte ajouté, 1 acte retiré, ' +
        '1 acte inchangé.',
    )
    const prix = texte(w.get(t('ecarts-prix')).text())
    expect(prix).toContain('15 000,00 CDF')
    expect(prix).toContain('Autre devise')
    expect(prix).toContain('+5,00 (25,0 %)')
  })

  it('shows the changes of a file before saving it', async () => {
    vi.mocked(api.voirFichier).mockResolvedValue(APERCU)
    vi.mocked(api.importerGrille).mockResolvedValue(grille(13, {}))
    const w = await monter()
    w.findComponent(SelectButton).vm.$emit('update:modelValue', 'changements')
    await flushPromises()
    await nouvelle(w)
    await joindre(w)
    await valider(w)
    expect(api.voirFichier).toHaveBeenCalledWith(1, '2026-07-01', expect.any(File))
    expect(api.importerGrille).not.toHaveBeenCalled()
    expect(w.get(t('nouvelle-nombre')).text()).toContain("Rien n'est encore enregistré")
    expect(w.get(t('nouvelle-valider')).text()).toBe('Enregistrer la version')
    // Another start: the changes shown no longer hold.
    w.findAllComponents(DatePicker)[0]!.vm.$emit('update:modelValue', new Date(2026, 7, 1))
    await flushPromises()
    expect(w.find(t('nouvelle-nombre')).exists()).toBe(false)
    vi.mocked(api.voirFichier).mockResolvedValue({ ...APERCU, remplace: true })
    await valider(w)
    expect(w.get(t('nouvelle-remplace')).text()).toContain('01/08/2026')
    expect(w.get(t('nouvelle-valider')).text()).toBe('Remplacer la version')
    await valider(w)
    expect(vi.mocked(api.importerGrille).mock.lastCall?.[3].remplace).toBe(true)
    // The new version opens, on its acts.
    expect(select(w, 'tarifs-version').props('modelValue')).toBe(13)
    expect(w.find(t('actes')).exists()).toBe(true)
    expect(w.find(t('nouvelle-dialog')).exists()).toBe(false)
  })

  it('lists the errors of a file', async () => {
    const erreurs = [{ ligne: 4, colonne: 'Prix unitaire', message: 'Prix illisible' }]
    vi.mocked(api.voirFichier).mockRejectedValue(
      new ApiError(400, 'HTTP 400', {}, { nombre: 300, erreurs }),
    )
    const w = await monter()
    await nouvelle(w)
    await joindre(w)
    await valider(w)
    expect(texte(w.get(t('nouvelle-erreurs-titre')).text())).toContain('300 erreurs à corriger')
    expect(w.get(t('nouvelle-erreurs')).text()).toContain('Prix illisible')
    expect(w.get(t('nouvelle-valider')).text()).toBe('Voir les changements')
    vi.mocked(api.voirFichier).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { fichier: ['La colonne « Devise » manque.'] }, {}),
    )
    await valider(w)
    expect(w.get(t('nouvelle-refus')).text()).toContain('Devise')
    expect(w.find(t('nouvelle-erreurs')).exists()).toBe(false)
  })

  it('starts a version from a copy, and says why it is refused', async () => {
    vi.mocked(api.creerGrille).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', { date_effet: ['Déjà une version.'] }, {}),
    )
    vi.mocked(api.creerGrille).mockResolvedValue(grille(12, {}))
    const w = await monter()
    await nouvelle(w)
    w.findAllComponents(RadioButton)[0]!.vm.$emit('update:modelValue', 'copie')
    await flushPromises()
    expect(texte(w.get(t('nouvelle-dialog')).text())).toContain('(celle du 01/01/2026)')
    await valider(w)
    expect(w.get(t('nouvelle-erreur')).text()).toBe('Déjà une version.')
    await valider(w)
    expect(api.creerGrille).toHaveBeenLastCalledWith(1, '2026-07-01', 'copie')
    expect(w.find(t('nouvelle-dialog')).exists()).toBe(false)
  })

  it('adds, corrects and withdraws an act', async () => {
    vi.mocked(api.creerActe).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', { devise: ['Ce champ est obligatoire.'] }, {}),
    )
    vi.mocked(api.corrigerActe).mockResolvedValue(ACTES[0]!)
    vi.mocked(api.retirerActe).mockResolvedValue()
    const w = await monter()
    await clic(w, 'actes-ajouter')
    const envoyer = async () => {
      await w.get(`${t('acte-dialog')} form`).trigger('submit')
      await flushPromises()
    }
    await envoyer()
    expect(api.creerActe).toHaveBeenCalledWith(12, {
      code: '',
      libelle: '',
      categorie: '',
      prix: null,
      devise: null,
    })
    expect(w.get(t('acte-dialog')).text()).toContain('Ce champ est obligatoire.')
    await w
      .findAll(`${t('acte-dialog')} button`)
      .find((b) => b.text() === 'Annuler')!
      .trigger('click')
    await clic(w, 'acte-corriger')
    w.findComponent(InputNumber).vm.$emit('update:modelValue', 26.5)
    await envoyer()
    expect(api.corrigerActe).toHaveBeenCalledWith(1, {
      code: 'C01',
      libelle: 'Acte 1',
      categorie: 'Consultations',
      prix: '26.50',
      devise: 'USD',
    })
    await clic(w, 'acte-retirer')
    expect(api.retirerActe).not.toHaveBeenCalled()
    await clic(w, 'confirmer')
    expect(api.retirerActe).toHaveBeenCalledWith(1)
  })

  it('asks before cancelling a version', async () => {
    vi.mocked(api.annulerGrille).mockResolvedValue(grille(12, { etat: 'annulee' }))
    const w = await monter()
    await clic(w, 'tarifs-annuler')
    expect(w.get(t('confirmer-dialog')).text()).toContain('01/07/2026')
    expect(api.annulerGrille).not.toHaveBeenCalled()
    await clic(w, 'confirmer')
    expect(api.annulerGrille).toHaveBeenCalledWith(12)
  })
})
