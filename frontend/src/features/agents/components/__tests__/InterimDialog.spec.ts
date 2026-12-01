import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/interims'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import InterimDialog from '../InterimDialog.vue'

vi.mock('@/features/agents/api/interims')
vi.mock('@/features/referentiels/api/referentiels')

const BROUILLON: api.InterimLigne = {
  id: 21,
  agent: 7,
  agent_matricule: 'ARPTC/0005/2018',
  agent_nom: 'Kabeya Jean',
  unite: 2,
  unite_code: 'BCAR',
  unite_nom: 'Bureau Carrière',
  unite_type: 'bureau',
  fonction: 5,
  fonction_code: 'CB',
  fonction_nom: 'Chef de bureau',
  titulaire_remplace: 8,
  titulaire_matricule: 'ARPTC/0013/2019',
  titulaire_nom: 'Ilunga',
  date_debut: '2026-03-01',
  date_fin: '2026-03-31',
  reference_decision: 'DEC/INT/1',
  date_decision: '2026-02-20',
  role: 'assure',
  en_cours: false,
  operation: {
    id: 9,
    type_operation: 'interim',
    statut: 'brouillon',
    statut_libelle: 'Brouillon',
    auteur: 1,
    dernier_motif: null,
  },
}

async function open(interim: api.InterimLigne | null = null) {
  const wrapper = mount(InterimDialog, {
    props: { agentId: 7, interim, visible: false },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('InterimDialog', () => {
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
    vi.mocked(referentiels.fetchUnites).mockResolvedValue([
      {
        id: 2,
        code: 'BCAR',
        nom: 'Bureau Carrière',
        parent: null,
        date_ouverture: '2015-01-01',
        date_fermeture: null,
      },
    ] as referentiels.Unite[])
    const fonction = (id: number, code: string, nom: string, niveau: number | null,
                      fermeture: string | null = null) =>
      ({ id, code, nom, niveau_hierarchique: niveau, date_ouverture: '2015-01-01',
         date_fermeture: fermeture }) as referentiels.Fonction // prettier-ignore
    vi.mocked(referentiels.fetchFonctions).mockResolvedValue([
      fonction(4, 'ATB', 'Attaché de bureau', 1),
      fonction(5, 'CB', 'Chef de bureau', 2),
      fonction(6, 'CS', 'Chef de service', 3),
      fonction(7, 'JUR', 'Juriste', null),
      fonction(8, 'OLD', 'Ancien chef', 3, '2020-01-01'),
    ])
    vi.mocked(api.apercuTitulaire).mockResolvedValue({
      titulaire: { id: 8, matricule: 'ARPTC/0013/2019', nom: 'Ilunga' },
      message: null,
    })
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('offers only open posts of responsibility (interims D2)', async () => {
    const wrapper = await open()
    expect(document.body.textContent).toContain('Nouvel intérim')
    const select = wrapper.findComponent({ name: 'Select' })
    const noms = (select.props('options') as { nom: string }[]).map((f) => f.nom)
    expect(noms).toEqual(['Chef de bureau', 'Chef de service'])
  })

  it('shows the replaced holder of a corrected interim (interims D3)', async () => {
    await open(BROUILLON)
    expect(document.body.textContent).toContain("Corriger l'intérim")
    expect(api.apercuTitulaire).toHaveBeenCalledWith(7, 2, 5, '2026-03-01')
    expect(el('interim-titulaire').textContent).toContain('Ilunga')
  })

  it('says when the post is vacant or explains a refusal', async () => {
    vi.mocked(api.apercuTitulaire).mockResolvedValueOnce({ titulaire: null, message: null })
    await open(BROUILLON)
    expect(el('interim-titulaire').textContent).toContain('Poste vacant')
    document.body.innerHTML = ''
    vi.mocked(api.apercuTitulaire).mockResolvedValueOnce({
      titulaire: null,
      message: "L'agent occupe lui-même ce poste le 01/03/2026.",
    })
    await open(BROUILLON)
    expect(el('interim-titulaire').textContent).toContain('occupe lui-même')
  })

  it('sends the correction and shows the server messages under their fields', async () => {
    const body = {
      fonction: ['Ce poste est déjà tenu par intérim par Mbuyi (T/1) du 01/03/2026 au 15/03/2026.'],
      non_field_errors: ['Cette saisie est en cours de validation.'],
    }
    vi.mocked(api.corrigerInterim).mockRejectedValue(
      new ApiError(400, body.non_field_errors[0]!, { fonction: body.fonction }, body),
    )
    await open(BROUILLON)
    el('interim-enregistrer').click()
    await flushPromises()
    expect(api.corrigerInterim).toHaveBeenCalledWith(7, 21, {
      unite: 2,
      fonction: 5,
      date_debut: '2026-03-01',
      date_fin: '2026-03-31',
      reference_decision: 'DEC/INT/1',
      date_decision: '2026-02-20',
    })
    expect(document.body.textContent).toContain('déjà tenu par intérim')
    expect(el('interim-erreur').textContent).toContain('en cours de validation')
  })

  it('creates a new interim', async () => {
    vi.mocked(api.ajouterInterim).mockResolvedValue(BROUILLON)
    const wrapper = await open()
    el('interim-enregistrer').click()
    await flushPromises()
    expect(api.ajouterInterim).toHaveBeenCalledWith(7, expect.objectContaining({ unite: null }))
    expect(wrapper.emitted('enregistre')).toHaveLength(1)
  })
})
