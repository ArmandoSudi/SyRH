import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/agents'
import { ApiError } from '@/shared/utils/http'

import ConjointDialog from '../ConjointDialog.vue'

vi.mock('@/features/agents/api/agents')

const CONJOINT: api.Conjoint = {
  id: 4,
  nom: 'Mbuyi',
  postnom: '',
  prenom: 'Ruth',
  date_naissance: '1985-05-02',
  lieu_naissance: 'Kananga',
  date_mariage: '2010-08-14',
  operation: null,
  fin: null,
}

async function open(conjoint: api.Conjoint | null = null) {
  const wrapper = mount(ConjointDialog, {
    props: { agentId: 7, conjoint, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const field = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLInputElement

async function type(test: string, value: string) {
  const input = field(test)
  input.value = value
  input.dispatchEvent(new Event('input'))
  await flushPromises()
}

describe('ConjointDialog', () => {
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

  it('adds the wife with her fields', async () => {
    vi.mocked(api.ajouterConjoint).mockResolvedValue(CONJOINT)
    const wrapper = await open()
    await type('c-nom', ' Mbuyi ')
    await type('c-prenom', 'Ruth')
    await type('c-lieu', 'Kananga')
    ;(document.querySelector('[data-test="conjoint-enregistrer"]') as HTMLElement).click()
    await flushPromises()
    expect(api.ajouterConjoint).toHaveBeenCalledWith(7, {
      nom: 'Mbuyi',
      postnom: '',
      prenom: 'Ruth',
      date_naissance: null,
      lieu_naissance: 'Kananga',
      date_mariage: null,
    })
    expect(wrapper.emitted('enregistre')).toEqual([[CONJOINT]])
  })

  it('corrects an existing wife, prefilled', async () => {
    vi.mocked(api.corrigerConjoint).mockResolvedValue(CONJOINT)
    await open(CONJOINT)
    expect(field('c-nom').value).toBe('Mbuyi')
    expect(document.body.textContent).toContain("Corriger l'épouse")
    ;(document.querySelector('[data-test="conjoint-enregistrer"]') as HTMLElement).click()
    await flushPromises()
    expect(api.corrigerConjoint).toHaveBeenCalledWith(7, 4, expect.objectContaining({
      date_mariage: '2010-08-14',
    })) // prettier-ignore
  })

  it("shows the server's errors under each field, and the agent's above", async () => {
    vi.mocked(api.ajouterConjoint).mockRejectedValue(
      new ApiError(400, 'HTTP 400', {
        date_mariage: ['La date du mariage ne peut pas être dans le futur.'],
        agent: ["L'époux d'une agente n'est pas pris en compte comme dépendant."],
      }),
    )
    await open()
    ;(document.querySelector('[data-test="conjoint-enregistrer"]') as HTMLElement).click()
    await flushPromises()
    expect(document.body.textContent).toContain('ne peut pas être dans le futur')
    expect(document.querySelector('[data-test="conjoint-erreur"]')?.textContent).toContain(
      "L'époux d'une agente",
    )
  })
})
