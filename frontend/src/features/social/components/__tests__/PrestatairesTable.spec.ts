import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import DatePicker from 'primevue/datepicker'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/social/api/prestataires'
import type { Convention, Prestataire } from '@/features/social/api/prestataires'
import SocialView from '@/features/social/views/SocialView.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/social/api/prestataires', async (original) => ({
  ...(await original<typeof api>()),
  fetchPrestataires: vi.fn<typeof api.fetchPrestataires>(),
  creerPrestataire: vi.fn<typeof api.creerPrestataire>(),
  corrigerPrestataire: vi.fn<typeof api.corrigerPrestataire>(),
  creerConvention: vi.fn<typeof api.creerConvention>(),
  corrigerConvention: vi.fn<typeof api.corrigerConvention>(),
}))

const convention = (id: number, extra: Partial<Convention>): Convention => ({
  id,
  prestataire: 1,
  numero: `C/${id}`,
  date_debut: '2026-01-01',
  date_fin: null,
  etat: 'en_vigueur',
  etat_libelle: 'En vigueur',
  ...extra,
})
const prestataire = (id: number, extra: Partial<Prestataire>): Prestataire => ({
  id,
  type: 'hopital',
  type_libelle: 'Hôpital',
  code: `P${id}`,
  nom: `Prestataire ${id}`,
  adresse: '',
  ville: 'Kinshasa',
  contact: '',
  telephone: '',
  courriel: '',
  etat: 'aucune',
  etat_libelle: 'Aucune',
  conventions: [],
  ...extra,
})
const terminee = { etat: 'terminee', etat_libelle: 'Terminée' } as const
const LISTE = [
  prestataire(1, {
    nom: 'Hôpital du Fleuve',
    code: 'HDF',
    telephone: '+243 81 000 0000',
    etat: 'en_vigueur',
    etat_libelle: 'En vigueur',
    conventions: [
      convention(12, { date_fin: '2026-12-31' }),
      convention(11, { date_debut: '2025-01-01', date_fin: '2025-12-31', ...terminee }),
    ],
  }),
  prestataire(2, {
    nom: 'Pharmacie du Port',
    type: 'pharmacie',
    type_libelle: 'Pharmacie',
    ville: 'Matadi',
  }),
]

const ECRIRE = ['prestataire', 'convention'].flatMap((m) => [
  `social.add_${m}`,
  `social.change_${m}`,
])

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
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof monter>>

const t = (nom: string) => `[data-test="${nom}"]`
const noms = (w: Wrapper) => w.findAll(t('prestataire')).map((b) => b.text())
const choisir = async (w: Wrapper, test: string, valeur: unknown) => {
  const select = w.findAllComponents(Select).find((s) => s.attributes('data-test') === test)!
  select.vm.$emit('update:modelValue', valeur)
  await flushPromises()
}
const dater = async (w: Wrapper, test: string, valeur: Date | null) => {
  const champ = w.findAllComponents(DatePicker).find((d) => d.attributes('data-test') === test)!
  champ.vm.$emit('update:modelValue', valeur)
  await flushPromises()
}
const envoyer = async (w: Wrapper, dialogue: string) => {
  await w.get(`${t(dialogue)} form`).trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.mocked(api.fetchPrestataires).mockResolvedValue(LISTE)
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

describe('Social › Prestataires', () => {
  it('lists the providers with the state of their agreement', async () => {
    const w = await monter()
    expect(noms(w)).toEqual(['Hôpital du Fleuve', 'Pharmacie du Port'])
    const table = w.get(t('prestataires')).text()
    expect(table).toContain("En vigueurjusqu'au 31/12/2026")
    expect(table).toContain('Aucune')
    expect(w.get(t('prestataires-compte')).text()).toBe('2 prestataires')
  })

  it('filters by text without accents, by type and by state', async () => {
    const w = await monter()
    await w.get(t('prestataires-texte')).setValue('hopital')
    expect(noms(w)).toEqual(['Hôpital du Fleuve'])
    await w.get(t('prestataires-texte')).setValue('MATADI')
    expect(noms(w)).toEqual(['Pharmacie du Port'])
    await w.get(t('prestataires-effacer')).trigger('click')
    await choisir(w, 'prestataires-type', 'pharmacie')
    expect(noms(w)).toEqual(['Pharmacie du Port'])
    await choisir(w, 'prestataires-etat', 'en_vigueur')
    expect(noms(w)).toEqual([])
    expect(w.text()).toContain('Aucun prestataire ne correspond')
  })

  it('says when the list is empty or could not be loaded', async () => {
    vi.mocked(api.fetchPrestataires).mockResolvedValue([])
    expect((await monter()).text()).toContain('Aucun prestataire enregistré.')
    vi.mocked(api.fetchPrestataires).mockRejectedValue(new ApiError(500, 'Panne'))
    expect((await monter()).get(t('prestataires-erreur')).text()).toContain('Panne')
  })

  it('opens the card with its agreements, newest first', async () => {
    const w = await monter()
    await w.findAll(t('prestataire'))[0]!.trigger('click')
    expect(w.get(t('fiche')).text()).toContain('+243 81 000 0000')
    const lignes = w.findAll(t('fiche-convention')).map((l) => l.text())
    expect(lignes[0]).toContain('du 01/01/2026 au 31/12/2026')
    expect(lignes[1]).toContain('Terminée')
  })

  it('gives no button to who only reads', async () => {
    const w = await monter([])
    await w.findAll(t('prestataire'))[0]!.trigger('click')
    expect(w.find(t('fiche')).exists()).toBe(true)
    for (const b of [
      'prestataires-ajouter',
      'fiche-corriger',
      'fiche-ajouter-convention',
      'fiche-corriger-convention',
    ])
      expect(w.find(t(b)).exists()).toBe(false)
  })

  it('saves a provider with its first agreement, then opens its card', async () => {
    const w = await monter()
    await w.get(t('prestataires-ajouter')).trigger('click')
    await flushPromises()
    await choisir(w, 'prestataire-type', 'optique')
    await w.get(t('prestataire-code')).setValue('opt')
    await w.get(t('prestataire-nom')).setValue('Optique Claire')
    await w.get(t('prestataire-ville')).setValue('Kinshasa')
    await dater(w, 'convention-debut', new Date(2026, 0, 1))

    vi.mocked(api.creerPrestataire).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', {
        code: ['Déjà pris.'],
        'convention.date_fin': ['Avant le début.'],
      }),
    )
    await envoyer(w, 'prestataire-dialog')
    expect(w.get(t('erreur-code')).text()).toBe('Déjà pris.')
    expect(w.get(t('erreur-fin')).text()).toBe('Avant le début.')
    expect(w.find(t('prestataire-refus')).exists()).toBe(false)

    const cree = prestataire(3, { nom: 'Optique Claire' })
    vi.mocked(api.creerPrestataire).mockResolvedValue(cree)
    vi.mocked(api.fetchPrestataires).mockResolvedValue([...LISTE, cree])
    await envoyer(w, 'prestataire-dialog')
    expect(vi.mocked(api.creerPrestataire).mock.lastCall![0]).toMatchObject({
      type: 'optique',
      code: 'opt',
      convention: { numero: '', date_debut: '2026-01-01', date_fin: null },
    })
    expect(w.get(t('fiche')).text()).toContain('Aucune convention enregistrée.')
  })

  it('saves a provider without agreement', async () => {
    const w = await monter()
    await w.get(t('prestataires-ajouter')).trigger('click')
    await flushPromises()
    await w.get(`${t('prestataire-avec-convention')} input`).setValue(false)
    expect(w.find(t('convention-debut')).exists()).toBe(false)
    vi.mocked(api.creerPrestataire).mockResolvedValue(LISTE[1]!)
    await envoyer(w, 'prestataire-dialog')
    expect(vi.mocked(api.creerPrestataire).mock.lastCall![0].convention).toBeNull()
  })

  it('shows above the form a refusal that belongs to no field', async () => {
    const w = await monter()
    await w.findAll(t('prestataire'))[1]!.trigger('click')
    await w.get(t('fiche-corriger')).trigger('click')
    await flushPromises()
    expect((w.get(t('prestataire-nom')).element as HTMLInputElement).value).toBe(
      'Pharmacie du Port',
    )
    vi.mocked(api.corrigerPrestataire).mockRejectedValue(
      new ApiError(400, 'x', {}, { non_field_errors: ['Déjà ce nom dans cette ville.'] }),
    )
    await envoyer(w, 'prestataire-dialog')
    expect(w.get(t('prestataire-refus')).text()).toBe('Déjà ce nom dans cette ville.')
    const [id, corps] = vi.mocked(api.corrigerPrestataire).mock.lastCall!
    expect([id, 'convention' in corps]).toEqual([2, false])
  })

  it('adds a renewal and ends an agreement early', async () => {
    const w = await monter()
    await w.findAll(t('prestataire'))[0]!.trigger('click')
    await w.get(t('fiche-ajouter-convention')).trigger('click')
    await flushPromises()
    await dater(w, 'convention-debut', new Date(2027, 0, 1))
    vi.mocked(api.creerConvention).mockResolvedValue(convention(13, {}))
    await envoyer(w, 'convention-dialog')
    expect(api.creerConvention).toHaveBeenCalledWith(1, {
      numero: '',
      date_debut: '2027-01-01',
      date_fin: null,
    })

    await w.findAll(t('fiche-corriger-convention'))[0]!.trigger('click')
    await flushPromises()
    await dater(w, 'convention-fin', new Date(2026, 5, 30))
    vi.mocked(api.corrigerConvention).mockResolvedValue(convention(12, {}))
    await envoyer(w, 'convention-dialog')
    expect(api.corrigerConvention).toHaveBeenCalledWith(12, {
      numero: 'C/12',
      date_debut: '2026-01-01',
      date_fin: '2026-06-30',
    })
    expect(api.fetchPrestataires).toHaveBeenCalledTimes(3)
  })
})
