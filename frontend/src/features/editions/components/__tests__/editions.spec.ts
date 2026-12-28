import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/editions/api/editions'
import DocumentsEditesCard from '@/features/editions/components/DocumentsEditesCard.vue'
import ModelesDocuments from '@/features/editions/components/ModelesDocuments.vue'
import * as http from '@/shared/utils/http'

vi.mock('@/features/editions/api/editions', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchModeles: vi.fn<typeof api.fetchModeles>(),
  fetchChamps: vi.fn<typeof api.fetchChamps>(),
  enregistrerModele: vi.fn<typeof api.enregistrerModele>(),
  essayerModele: vi.fn<typeof api.essayerModele>(),
  fetchDocuments: vi.fn<typeof api.fetchDocuments>(),
  fetchModelesEnUsage: vi.fn<typeof api.fetchModelesEnUsage>(),
  preparerDocument: vi.fn<typeof api.preparerDocument>(),
  editerDocument: vi.fn<typeof api.editerDocument>(),
  fetchDocumentPdf: vi.fn<typeof api.fetchDocumentPdf>(),
}))

const MODELE: api.ModeleDocument = {
  id: 1,
  code: 'AS',
  nom: 'Attestation de service',
  genre: 'attestation',
  genre_libelle: 'Attestation',
  titre: 'ATTESTATION',
  corps: 'Atteste que ',
  signataire: 'Le Directeur',
  actif: true,
  documents: 2,
}
const DOCUMENT: api.DocumentEdite = {
  id: 5,
  numero: 'AS/0001/2026',
  jour: '2026-12-28',
  modele_nom: 'Attestation de service',
  titre: 'ATTESTATION',
  motif_annulation: '',
  auteur: 'Tshala',
}
const FICHIER = { nom: 'x.pdf', contenu: new Blob() }

function options(permissions: string[]) {
  const pinia = createPinia()
  setActivePinia(pinia)
  vi.spyOn(useAuthStore(), 'can').mockImplementation((p) => permissions.includes(p ?? ''))
  return { global: { plugins: [pinia, PrimeVue, ToastService] }, attachTo: document.body }
}
const corps = <T extends HTMLElement>(nom: string) =>
  document.querySelector<T>(`[data-test=${nom}]`)!

beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
  vi.spyOn(http, 'telecharger').mockImplementation(() => {})
})
afterEach(() => {
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

describe('« Modèles de documents »', () => {
  it('inserts a field at the cursor, tries, then saves', async () => {
    vi.mocked(api.fetchModeles).mockResolvedValue([MODELE])
    vi.mocked(api.fetchChamps).mockResolvedValue([{ nom: 'grade', libelle: 'Grade', exemple: 'x' }])
    vi.mocked(api.essayerModele).mockResolvedValue(FICHIER)
    vi.mocked(api.enregistrerModele).mockResolvedValue(MODELE)
    const wrapper = mount(ModelesDocuments, options(['editions.change_modeledocument']))
    await flushPromises()
    await wrapper.get('[data-test=modele-corriger]').trigger('click')
    await flushPromises()
    expect(corps<HTMLInputElement>('modele-code').disabled).toBe(true)
    corps<HTMLTextAreaElement>('texte-corps').setSelectionRange(0, 0)
    const champ = wrapper
      .findAllComponents(Select)
      .find((s) => s.attributes('data-test') === 'modele-champ')!
    champ.vm.$emit('update:modelValue', { nom: 'grade', libelle: 'Grade', exemple: 'x' })
    await flushPromises()
    expect(corps<HTMLTextAreaElement>('texte-corps').value).toBe('{{grade}}Atteste que ')
    corps('modele-essayer').click()
    await flushPromises()
    expect(http.telecharger).toHaveBeenCalledWith(FICHIER)
    corps('modele-enregistrer').click()
    await flushPromises()
    expect(vi.mocked(api.enregistrerModele).mock.calls[0]).toMatchObject([
      1,
      { corps: '{{grade}}Atteste que ', actif: true },
    ])
  })
})

describe('« Attestations et décisions »', () => {
  it('fills a template, says what is missing, issues and opens the PDF', async () => {
    vi.mocked(api.fetchDocuments).mockResolvedValue([])
    vi.mocked(api.fetchModelesEnUsage).mockResolvedValue([
      { id: 1, nom: MODELE.nom, genre_libelle: 'Attestation' },
    ])
    const textes = { titre: 'T', corps: 'Au grade de [à compléter : grade]', signataire: 'D' }
    vi.mocked(api.preparerDocument).mockResolvedValue(textes)
    vi.mocked(api.editerDocument).mockResolvedValue(DOCUMENT)
    vi.mocked(api.fetchDocumentPdf).mockResolvedValue(FICHIER)
    const wrapper = mount(DocumentsEditesCard, {
      props: { agentId: 7 },
      ...options(['editions.add_documentedite']),
    })
    await flushPromises()
    await wrapper.get('[data-test=edition-nouvelle]').trigger('click')
    await flushPromises()
    wrapper.findComponent(Select).vm.$emit('update:modelValue', 1)
    await flushPromises()
    expect(corps('editer-manque')).not.toBeNull()
    const zone = corps<HTMLTextAreaElement>('texte-corps')
    zone.value = 'Au grade de Attaché'
    zone.dispatchEvent(new Event('input'))
    await flushPromises()
    expect(corps('editer-manque')).toBeNull()
    corps('editer-valider').click()
    await flushPromises()
    expect(api.editerDocument).toHaveBeenCalledWith({
      ...textes,
      corps: 'Au grade de Attaché',
      agent: 7,
      modele: 1,
    })
    expect(api.fetchDocumentPdf).toHaveBeenCalledWith(5)
  })

  it('only reads for the others', async () => {
    vi.mocked(api.fetchDocuments).mockResolvedValue([
      { ...DOCUMENT, motif_annulation: 'Erreur de nom' },
    ])
    const wrapper = mount(DocumentsEditesCard, { props: { agentId: 7 }, ...options([]) })
    await flushPromises()
    expect(wrapper.get('[data-test=edition]').text()).toContain('Erreur de nom')
    expect(wrapper.find('[data-test=edition-nouvelle]').exists()).toBe(false)
    expect(wrapper.find('[data-test=edition-annuler]').exists()).toBe(false)
  })
})
