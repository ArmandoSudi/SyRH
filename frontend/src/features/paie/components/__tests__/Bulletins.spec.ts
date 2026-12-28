import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/bulletins'
import type { EnTete } from '@/features/paie/api/bulletins'
import * as http from '@/shared/utils/http'
import { ApiError } from '@/shared/utils/http'

import BulletinButton from '../BulletinButton.vue'
import EnTetesTable from '../EnTetesTable.vue'

vi.mock('@/features/paie/api/bulletins')
vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof http>()),
  telecharger: vi.fn<typeof http.telecharger>(),
}))

const FICHIER = { nom: 'bulletin.pdf', contenu: new Blob(['%PDF-']) }
const VERROU = 'La paie de novembre 2026 est clôturée : cet en-tête ne se corrige plus.'
const ANCIEN: EnTete = {
  id: 1,
  date_effet: '2026-01-01',
  adresse: '1, rue A\nKinshasa',
  logo: false,
  correction_refusee: VERROU,
}
const NOUVEAU: EnTete = {
  id: 2,
  date_effet: '2026-12-01',
  adresse: '2, rue B\nKinshasa',
  logo: true,
  correction_refusee: '',
}

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

const EDITEUR = ['paie.add_entetebulletin', 'paie.change_entetebulletin']
const global = { plugins: [PrimeVue, ToastService], stubs: { teleport: true } }

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.stubGlobal(
    'matchMedia',
    vi.fn<() => Partial<MediaQueryList>>(() => ({
      matches: false,
      addEventListener: vi.fn<MediaQueryList['addEventListener']>(),
      removeEventListener: vi.fn<MediaQueryList['removeEventListener']>(),
    })),
  )
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('BulletinButton', () => {
  it('downloads an agent’s payslip once, and shows that it is being made', async () => {
    let fini: (fichier: typeof FICHIER) => void = () => {}
    vi.mocked(api.fetchBulletins).mockReturnValue(new Promise((resolve) => (fini = resolve)))
    const wrapper = mount(BulletinButton, {
      props: { mois: '2026-11', agent: { id: 7, nom: 'Kabeya' } },
      global,
    })
    const bouton = wrapper.get('[data-test="bulletin-agent"]')
    expect(bouton.attributes('aria-label')).toBe('Télécharger le bulletin de Kabeya, novembre 2026')
    await bouton.trigger('click')
    expect(bouton.attributes('disabled')).toBeDefined()
    await bouton.trigger('click')
    expect(api.fetchBulletins).toHaveBeenCalledExactlyOnceWith('2026-11', 7)
    fini(FICHIER)
    await flushPromises()
    expect(http.telecharger).toHaveBeenCalledExactlyOnceWith(FICHIER)
    expect(bouton.attributes('disabled')).toBeUndefined()
  })

  it('says why the payslips of the month are refused', async () => {
    vi.mocked(api.fetchBulletins).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { mois: ['Ce mois n’a pas encore de bulletins.'] }),
    )
    const wrapper = mount(BulletinButton, { props: { mois: '2026-12' }, global })
    await wrapper.get('[data-test="bulletins"]').trigger('click')
    await flushPromises()
    expect(api.fetchBulletins).toHaveBeenCalledWith('2026-12', undefined)
    expect(wrapper.get('[data-test="bulletin-refus"]').text()).toBe(
      'Ce mois n’a pas encore de bulletins.',
    )
    expect(http.telecharger).not.toHaveBeenCalled()
  })
})

describe('Paie › En-tête du bulletin', () => {
  async function mountTable(versions: EnTete[]) {
    vi.mocked(api.fetchEnTetes).mockResolvedValue(versions)
    const wrapper = mount(EnTetesTable, { global, attachTo: document.body })
    await flushPromises()
    return wrapper
  }
  const trouver = (nom: string) => `[data-test="${nom}"]`

  it('lists the versions and says why one is locked', async () => {
    signIn(...EDITEUR)
    const wrapper = await mountTable([NOUVEAU, ANCIEN])
    const lignes = wrapper.findAll('[data-test="en-tetes"] tbody tr')
    expect(lignes[0]!.text()).toContain('01/12/2026')
    expect(lignes[0]!.text()).toContain('Autre logo')
    expect(lignes[0]!.find(trouver('en-tete-corriger')).exists()).toBe(true)
    expect(lignes[1]!.text()).toContain("Logo de l'ARPTC")
    expect(lignes[1]!.get(trouver('en-tete-verrou')).text()).toBe(VERROU)
    expect(lignes[1]!.find(trouver('en-tete-corriger')).exists()).toBe(false)
  })

  it('has nothing to change for a reader, and tells what prints without a header', async () => {
    signIn()
    const wrapper = await mountTable([])
    expect(wrapper.get(trouver('en-tetes-vide')).text()).toContain('sans adresse')
    expect(wrapper.find(trouver('en-tete-ajouter')).exists()).toBe(false)
  })

  it('adds a version from the latest address, after a preview', async () => {
    signIn(...EDITEUR)
    vi.mocked(api.fetchSpecimen).mockResolvedValue(FICHIER)
    vi.mocked(api.creerEnTete).mockResolvedValue(NOUVEAU)
    URL.createObjectURL = vi.fn<typeof URL.createObjectURL>(() => 'blob:apercu')
    URL.revokeObjectURL = vi.fn<typeof URL.revokeObjectURL>()
    const wrapper = await mountTable([ANCIEN])
    await wrapper.get(trouver('en-tete-ajouter')).trigger('click')
    await flushPromises()
    const adresse = wrapper.get(trouver('en-tete-saisie-adresse'))
    expect((adresse.element as HTMLTextAreaElement).value).toBe(ANCIEN.adresse)
    await adresse.setValue('3, rue C')
    const logo = new File(['x'], 'logo.png', { type: 'image/png' })
    const fichier = wrapper.get(trouver('en-tete-fichier'))
    Object.defineProperty(fichier.element, 'files', { value: [logo] })
    await fichier.trigger('change')
    expect(wrapper.get(trouver('en-tete-logo-choisi')).text()).toBe('logo.png')

    const saisi = { date_effet: null, adresse: '3, rue C', logo, logo_arptc: false }
    await wrapper.get(trouver('en-tete-apercu')).trigger('click')
    await flushPromises()
    expect(api.fetchSpecimen).toHaveBeenCalledWith(saisi, null)
    expect(wrapper.get(trouver('en-tete-pdf')).attributes('src')).toBe('blob:apercu#navpanes=0')
    expect(api.creerEnTete).not.toHaveBeenCalled()

    await wrapper.get('[data-test="en-tete-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.creerEnTete).toHaveBeenCalledWith(saisi)
    expect(api.fetchEnTetes).toHaveBeenCalledTimes(2)
    expect(wrapper.find(trouver('en-tete-dialog')).exists()).toBe(false)
  })

  it('corrects one, back to the logo of the ARPTC, and shows each refusal on its field', async () => {
    signIn(...EDITEUR)
    vi.mocked(api.corrigerEnTete).mockRejectedValue(
      new ApiError(400, 'HTTP 400', { date_effet: ['Trop tôt.'], adresse: ['Trop longue.'] }),
    )
    const wrapper = await mountTable([NOUVEAU])
    await wrapper.get(trouver('en-tete-corriger')).trigger('click')
    await flushPromises()
    expect(wrapper.get(trouver('en-tete-logo-choisi')).text()).toContain('Autre logo')
    await wrapper.get(trouver('en-tete-logo-arptc')).trigger('click')
    expect(wrapper.get(trouver('en-tete-logo-choisi')).text()).toBe("Logo de l'ARPTC")
    await wrapper.get('[data-test="en-tete-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.corrigerEnTete).toHaveBeenCalledWith(2, {
      date_effet: '2026-12-01',
      adresse: NOUVEAU.adresse,
      logo: null,
      logo_arptc: true,
    })
    expect(wrapper.get(trouver('erreur-date')).text()).toBe('Trop tôt.')
    expect(wrapper.get(trouver('erreur-adresse')).text()).toBe('Trop longue.')
  })
})
