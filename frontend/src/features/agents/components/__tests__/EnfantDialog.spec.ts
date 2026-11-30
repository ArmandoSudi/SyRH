import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/agents'
import { ApiError } from '@/shared/utils/http'

import EnfantDialog from '../EnfantDialog.vue'

vi.mock('@/features/agents/api/agents')

const ENFANT: api.Enfant = {
  id: 5,
  nom: 'Mbuyi',
  postnom: '',
  prenom: 'Grâce',
  sexe: 'F',
  date_naissance: '2016-02-03',
  lieu_naissance: 'Kinshasa',
  age: 9,
  date_limite: null,
  operation: null,
  fin: null,
}

async function open(enfant: api.Enfant | null = null) {
  const wrapper = mount(EnfantDialog, {
    props: { agentId: 7, enfant, visible: false },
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

async function save() {
  ;(document.querySelector('[data-test="enfant-enregistrer"]') as HTMLElement).click()
  await flushPromises()
}

describe('EnfantDialog', () => {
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

  it('adds a child with its fields', async () => {
    vi.mocked(api.ajouterEnfant).mockResolvedValue(ENFANT)
    const wrapper = await open()
    expect(document.body.textContent).toContain('Ajouter un enfant')
    await type('e-nom', ' Mbuyi ')
    await type('e-prenom', 'Grâce')
    await type('e-lieu', 'Kinshasa')
    ;(document.querySelector('#enfant-sexe-F') as HTMLInputElement).click()
    await flushPromises()
    await save()
    expect(api.ajouterEnfant).toHaveBeenCalledWith(7, {
      nom: 'Mbuyi',
      postnom: '',
      prenom: 'Grâce',
      sexe: 'F',
      date_naissance: null,
      lieu_naissance: 'Kinshasa',
    })
    expect(wrapper.emitted('enregistre')).toEqual([[ENFANT]])
  })

  it('corrects an existing child, prefilled', async () => {
    vi.mocked(api.corrigerEnfant).mockResolvedValue(ENFANT)
    await open(ENFANT)
    expect(field('e-nom').value).toBe('Mbuyi')
    expect(document.body.textContent).toContain("Corriger l'enfant")
    await save()
    expect(api.corrigerEnfant).toHaveBeenCalledWith(7, 5, expect.objectContaining({
      sexe: 'F',
      date_naissance: '2016-02-03',
    })) // prettier-ignore
  })

  it("shows the server's errors under each field, and the others above", async () => {
    vi.mocked(api.ajouterEnfant).mockRejectedValue(
      new ApiError(400, 'HTTP 400', {
        nom: ["Cet enfant est déjà enregistré pour l'agent ARPTC/0001/2008."],
        sexe: ['Ce champ est obligatoire.'],
        non_field_errors: ['Cet enfant est en cours de validation ou validé.'],
      }),
    )
    await open()
    await save()
    expect(document.body.textContent).toContain('déjà enregistré pour')
    expect(document.body.textContent).toContain('Ce champ est obligatoire.')
    expect(document.querySelector('[data-test="enfant-erreur"]')?.textContent).toContain(
      'en cours de validation',
    )
  })
})
