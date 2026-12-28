import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import * as api from '@/features/listes/api/listes'
import ListesView from '@/features/listes/views/ListesView.vue'
import * as http from '@/shared/utils/http'

vi.mock('@/features/listes/api/listes', async (reel) => ({
  ...(await reel<typeof api>()),
  fetchSources: vi.fn<typeof api.fetchSources>(),
  fetchListes: vi.fn<typeof api.fetchListes>(),
  fetchValeurs: vi.fn<typeof api.fetchValeurs>(),
  fetchApercu: vi.fn<typeof api.fetchApercu>(),
  exporterListe: vi.fn<typeof api.exporterListe>(),
  enregistrerListe: vi.fn<typeof api.enregistrerListe>(),
}))

const COLONNES: api.Colonne[] = [
  { cle: 'agent', libelle: 'Agent', nature: 'texte' },
  { cle: 'grade', libelle: 'Grade', nature: 'choix' },
]
const DEFINITION: api.Definition = {
  source: 'agents',
  colonnes: ['agent', 'grade'],
  filtres: [],
  tris: [],
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  vi.stubGlobal('matchMedia', () => ({ matches: false, addEventListener() {}, removeEventListener() {} })) // prettier-ignore
  vi.spyOn(http, 'telecharger').mockImplementation(() => {})
  vi.mocked(api.fetchSources).mockResolvedValue({
    sources: [
      { cle: 'agents', libelle: 'Agents', periode: false, colonnes: COLONNES },
      { cle: 'absences', libelle: 'Absences', periode: true, colonnes: COLONNES },
    ],
    standards: [{ cle: 'personnel', nom: 'Personnel', definition: DEFINITION }],
  })
  vi.mocked(api.fetchListes).mockResolvedValue([])
  vi.mocked(api.fetchValeurs).mockResolvedValue(['Attaché', ''])
  vi.mocked(api.fetchApercu).mockImplementation(async (d) => ({
    total: 250,
    colonnes: d.colonnes.map((cle) => COLONNES.find((c) => c.cle === cle)!),
    lignes: [d.colonnes.map((c) => (c === 'agent' ? 'Kabongo' : ''))],
  }))
})
afterEach(() => {
  vi.useRealTimers()
  vi.clearAllMocks()
  document.body.innerHTML = ''
})

async function monter() {
  const wrapper = mount(ListesView, {
    global: { plugins: [PrimeVue, ToastService] },
    attachTo: document.body,
  })
  await patienter()
  return wrapper
}
async function patienter() {
  await flushPromises()
  vi.advanceTimersByTime(300)
  await flushPromises()
}
const demandee = () => vi.mocked(api.fetchApercu).mock.lastCall![0]

describe('« Listes »', () => {
  it('opens the first standard list and shows its first rows', async () => {
    const wrapper = await monter()
    expect(demandee()).toEqual(DEFINITION)
    expect(wrapper.get('[data-test=liste-total]').text()).toBe('250 lignes')
    expect(wrapper.get('[data-test=liste-apercu] tbody').text()).toBe('Kabongo—')
  })

  it('moves a column, filters once the filter is complete, and exports what is shown', async () => {
    const wrapper = await monter()
    await wrapper.get('[data-test=colonne-reculer]').trigger('click')
    await patienter()
    expect(demandee().colonnes).toEqual(['grade', 'agent'])

    const avant = vi.mocked(api.fetchApercu).mock.calls.length
    await wrapper.get('[data-test=filtre-ajouter]').trigger('click')
    const colonne = wrapper
      .findAllComponents(Select)
      .find((s) => s.attributes('data-test') === 'filtre-colonne')!
    colonne.vm.$emit('update:modelValue', 'agent')
    await patienter()
    expect(api.fetchApercu).toHaveBeenCalledTimes(avant)
    await wrapper.get('[data-test=filtre-texte]').setValue('kab')
    await patienter()
    expect(demandee().filtres).toEqual([{ colonne: 'agent', operateur: 'contient', valeur: 'kab' }])

    const fichier = { nom: 'x.xlsx', contenu: new Blob() }
    vi.mocked(api.exporterListe).mockResolvedValue(fichier)
    await wrapper.get('[data-test=liste-excel]').trigger('click')
    await flushPromises()
    expect(vi.mocked(api.exporterListe).mock.calls[0]!.slice(0, 3)).toEqual([
      'excel',
      'Personnel',
      demandee(),
    ])
    expect(http.telecharger).toHaveBeenCalledWith(fichier)
  })

  it('saves the list under a name', async () => {
    vi.mocked(api.enregistrerListe).mockImplementation(async (_, corps) => ({
      id: 4,
      mienne: true,
      auteur: 'Moi',
      ...corps,
    }))
    const wrapper = await monter()
    await wrapper.get('[data-test=liste-enregistrer]').trigger('click')
    await flushPromises()
    const nom = document.querySelector<HTMLInputElement>('[data-test=liste-nom]')!
    nom.value = 'Mes attachés'
    nom.dispatchEvent(new Event('input'))
    document.querySelector<HTMLButtonElement>('[data-test=enregistrer-valider]')!.click()
    await patienter()
    expect(api.enregistrerListe).toHaveBeenCalledWith(null, {
      nom: 'Mes attachés',
      partagee: false,
      definition: DEFINITION,
    })
    expect(wrapper.get('h2').text()).toContain('Mes attachés')
    expect(wrapper.find('[data-test=liste-retirer]').exists()).toBe(true)
  })

  it('says why a list is refused', async () => {
    vi.mocked(api.fetchApercu).mockRejectedValue(new http.ApiError(400, 'La fin précède le début.'))
    const wrapper = await monter()
    expect(wrapper.get('[data-test=liste-erreur]').text()).toContain('La fin précède')
  })
})
