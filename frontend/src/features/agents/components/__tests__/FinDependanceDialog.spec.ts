import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/agents'
import { ApiError } from '@/shared/utils/http'

import FinDependanceDialog, { type DependantCible } from '../FinDependanceDialog.vue'

vi.mock('@/features/agents/api/agents')

const FIN: api.FinDependance = {
  id: 9,
  motif: 'mariage_enfant',
  motif_libelle: "Mariage de l'enfant",
  date_fin: '2024-03-01',
  operation: null,
}
const ENFANT: DependantCible = { type: 'enfant', id: 5, nom: 'Mbuyi Grâce', fin: null }
const EPOUSE: DependantCible = { type: 'conjoint', id: 4, nom: 'Mbuyi Ruth', fin: null }

async function open(dependant: DependantCible) {
  const wrapper = mount(FinDependanceDialog, {
    props: { agentId: 7, dependant, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const motifs = () =>
  [...document.querySelectorAll('[data-test="fin-motifs"] label')].map((l) => l.textContent?.trim())

async function save() {
  ;(document.querySelector('[data-test="fin-enregistrer"]') as HTMLElement).click()
  await flushPromises()
}

describe('FinDependanceDialog', () => {
  beforeEach(() => {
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

  it('offers only the causes allowed for the dependant', async () => {
    await open(EPOUSE)
    expect(motifs()).toEqual(['Décès', 'Divorce'])
    document.body.innerHTML = ''
    await open(ENFANT)
    expect(motifs()).toEqual(['Décès', "Mariage de l'enfant"])
  })

  it('records the end of a child with its cause, and names the piece', async () => {
    vi.mocked(api.ajouterFin).mockResolvedValue(FIN)
    const wrapper = await open(ENFANT)
    ;(document.querySelector('#fin-motif-mariage_enfant') as HTMLInputElement).click()
    await flushPromises()
    expect(document.querySelector('[data-test="fin-piece"]')?.textContent).toContain(
      'Acte de mariage',
    )
    await save()
    expect(api.ajouterFin).toHaveBeenCalledWith(7, {
      conjoint: null,
      enfant: 5,
      motif: 'mariage_enfant',
      date_fin: null,
    })
    expect(wrapper.emitted('enregistre')).toEqual([[FIN]])
  })

  it('corrects an existing end, prefilled', async () => {
    vi.mocked(api.corrigerFin).mockResolvedValue(FIN)
    await open({ ...ENFANT, fin: FIN })
    expect(document.body.textContent).toContain('Corriger la fin de qualité')
    await save()
    expect(api.corrigerFin).toHaveBeenCalledWith(7, 9, {
      motif: 'mariage_enfant',
      date_fin: '2024-03-01',
    })
  })

  it("shows the server's errors under each field, and the others above", async () => {
    vi.mocked(api.ajouterFin).mockRejectedValue(
      new ApiError(400, 'HTTP 400', {
        date_fin: ['La date de fin ne peut pas être dans le futur.'],
        enfant: ['La fin de la qualité de dépendant est déjà enregistrée pour ce dépendant.'],
      }),
    )
    await open(ENFANT)
    await save()
    expect(document.body.textContent).toContain('ne peut pas être dans le futur')
    expect(document.querySelector('[data-test="fin-erreur"]')?.textContent).toContain(
      'déjà enregistrée',
    )
  })
})
