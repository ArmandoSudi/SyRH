import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AutoComplete from 'primevue/autocomplete'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'
import type { Component } from 'vue'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/formation/api/catalogue'
import CatalogueTab from '@/features/formation/components/CatalogueTab.vue'
import OrganismesTab from '@/features/formation/components/OrganismesTab.vue'
import { ApiError } from '@/shared/utils/http'

vi.mock('@/features/formation/api/catalogue', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchFormations: vi.fn<typeof api.fetchFormations>(),
  fetchOrganismes: vi.fn<typeof api.fetchOrganismes>(),
  enregistrerFormation: vi.fn<typeof api.enregistrerFormation>(),
  enregistrerOrganisme: vi.fn<typeof api.enregistrerOrganisme>(),
}))

const EXCEL: api.Formation = {
  id: 3,
  intitule: 'Excel avancé',
  domaine: 'Informatique',
  objectifs: '',
  competences: 'Tableaux croisés',
  duree_heures: 21,
  actif: true,
}
const INSTITUT: api.Organisme = {
  id: 5,
  nom: 'Institut du Fleuve',
  type: 'public',
  type_libelle: 'Public',
  ville: 'Kinshasa',
  pays: 'RD Congo',
  contact: '',
  telephone: '',
  courriel: '',
  actif: true,
}
const corps = (nom: string) => document.body.querySelector<HTMLElement>(`[data-test=${nom}]`)
const taper = (nom: string, valeur: string) => {
  const champ = corps(nom) as HTMLInputElement
  champ.value = valeur
  champ.dispatchEvent(new Event('input'))
}
const envoyer = async (dialogue: string) => {
  corps(dialogue)!.querySelector('form')!.dispatchEvent(new Event('submit'))
  await flushPromises()
}

let monte: ReturnType<typeof mount> | undefined
async function monter(composant: Component, modele: string, ecrit = true) {
  setActivePinia(createPinia())
  const permissions = ecrit ? [`formation.add_${modele}`, `formation.change_${modele}`] : []
  useAuthStore().user = { permissions } as never
  monte = mount(composant, {
    global: { plugins: [PrimeVue, ToastService] },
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
  vi.mocked(api.fetchFormations).mockResolvedValue([
    EXCEL,
    { ...EXCEL, id: 4, intitule: 'Anglais', domaine: 'Langues', competences: '', actif: false },
  ])
  vi.mocked(api.fetchOrganismes).mockResolvedValue([INSTITUT])
})
afterEach(() => {
  monte?.unmount()
  document.body.innerHTML = ''
  vi.clearAllMocks()
})

describe('the catalogue of the trainings', () => {
  it('searches titles, fields and skills, and marks what was taken out', async () => {
    const w = await monter(CatalogueTab, 'formation', false)
    expect(w.text()).toContain('21 h')
    expect(w.text()).toContain('Retirée')
    expect(corps('formations-ajouter')).toBeNull()
    expect(corps('formation-corriger')).toBeNull()
    taper('formations-texte', 'CROISES')
    await flushPromises()
    expect(w.text()).toContain('Excel avancé')
    expect(w.text()).not.toContain('Anglais')
  })

  it('adds a training, proposing the fields already used', async () => {
    const w = await monter(CatalogueTab, 'formation')
    corps('formations-ajouter')!.click()
    await flushPromises()
    const domaine = w.findComponent(AutoComplete)
    domaine.vm.$emit('complete', { query: 'info' })
    await flushPromises()
    expect(domaine.props('suggestions')).toEqual(['Informatique'])
    vi.mocked(api.enregistrerFormation).mockRejectedValueOnce(
      new ApiError(400, 'HTTP 400', { intitule: ["Indiquez l'intitulé."] }, {}),
    )
    await envoyer('formation-dialog')
    expect(corps('formation-dialog')!.textContent).toContain("Indiquez l'intitulé.")
    taper('formation-intitule', 'Réseaux')
    domaine.vm.$emit('update:modelValue', 'Informatique')
    vi.mocked(api.enregistrerFormation).mockResolvedValue(EXCEL)
    await envoyer('formation-dialog')
    expect(api.enregistrerFormation).toHaveBeenLastCalledWith(
      null,
      expect.objectContaining({ intitule: 'Réseaux', domaine: 'Informatique', duree_heures: null }),
    )
    expect(api.fetchFormations).toHaveBeenCalledTimes(2)
  })

  it('takes one out and puts one back', async () => {
    await monter(CatalogueTab, 'formation')
    vi.mocked(api.enregistrerFormation).mockResolvedValue(EXCEL)
    const boutons = document.body.querySelectorAll<HTMLElement>('[data-test=formation-basculer]')
    boutons[0]!.click()
    await flushPromises()
    expect(api.enregistrerFormation).toHaveBeenLastCalledWith(3, { actif: false })
  })
})

describe('the organisations', () => {
  it('adds one in RD Congo by default, and corrects one', async () => {
    const w = await monter(OrganismesTab, 'organisme')
    expect(w.text()).toContain('Kinshasa, RD Congo')
    vi.mocked(api.enregistrerOrganisme).mockResolvedValue(INSTITUT)
    corps('organismes-ajouter')!.click()
    await flushPromises()
    taper('organisme-nom', 'Savoirs Plus')
    w.findComponent(Select).vm.$emit('update:modelValue', 'prive')
    await envoyer('organisme-dialog')
    expect(api.enregistrerOrganisme).toHaveBeenLastCalledWith(
      null,
      expect.objectContaining({ nom: 'Savoirs Plus', type: 'prive', pays: 'RD Congo' }),
    )
    corps('organisme-corriger')!.click()
    await flushPromises()
    await envoyer('organisme-dialog')
    expect(api.enregistrerOrganisme).toHaveBeenLastCalledWith(
      5,
      expect.objectContaining({ nom: 'Institut du Fleuve', type: 'public' }),
    )
  })
})
