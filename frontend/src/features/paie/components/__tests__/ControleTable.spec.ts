import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/controle'
import type { CauseEcart, Controle, EcartAgent } from '@/features/paie/api/controle'
import * as periodesApi from '@/features/paie/api/periodes'
import type { PeriodePaie } from '@/features/paie/api/periodes'
import * as referentiels from '@/features/referentiels/api/referentiels'
import * as http from '@/shared/utils/http'
import { ApiError } from '@/shared/utils/http'

import ControleTable from '../ControleTable.vue'

vi.mock('@/features/paie/api/controle', async (original) => ({
  ...(await original<typeof api>()),
  fetchControle: vi.fn<typeof api.fetchControle>(),
  fetchControleFichier: vi.fn<typeof api.fetchControleFichier>(),
  justifierEcart: vi.fn<typeof api.justifierEcart>(),
  retirerJustification: vi.fn<typeof api.retirerJustification>(),
}))
vi.mock('@/features/paie/api/periodes')
vi.mock('@/features/referentiels/api/referentiels')
vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof http>()),
  telecharger: vi.fn<typeof http.telecharger>(),
}))

const MOTIF = 'Grade saisi par erreur, décision 12/2026.'
const ECRITE = { id: 7, motif: MOTIF, auteur: 'Ilunga Rose', le: '2026-12-16T09:00:00Z' }

const cause = (code: string, libelle: string, detail: string, anomalie = false): CauseEcart => ({
  code,
  libelle,
  detail,
  anomalie,
  justification: null,
})

/** Built at each test: the screen puts the justifications in it. */
function controle(extra: Partial<Controle> = {}): Controle {
  const agents: EcartAgent[] = [
    {
      genre: 'variation',
      agent: 1,
      matricule: 'M1',
      agent_nom: 'Banza Alice',
      unite_nom: 'Bureau carrière',
      unites: [12, 1],
      net_avant: '1021.80',
      net_apres: '1180.00',
      ecart: '158.20',
      rubriques: [
        {
          cle: 'salaire_base',
          libelle: 'Salaire de base',
          nature: 'gain',
          avant: '780.00',
          apres: '1000.00',
          effet: '220.00',
          causes: ['grade'],
        },
        {
          cle: 'cnss',
          libelle: 'CNSS',
          nature: 'retenue',
          avant: '39.00',
          apres: '50.00',
          effet: '-11.00',
          causes: ['grade'],
        },
      ],
      causes: [cause('grade', 'Changement de grade', 'Grade GA → GB — dossier modifié', true)],
    },
    {
      genre: 'sortie',
      agent: 2,
      matricule: 'M2',
      agent_nom: 'Kalala Jean',
      unite_nom: 'Service paie',
      unites: [20],
      net_avant: '87.90',
      net_apres: '0.00',
      ecart: '-87.90',
      rubriques: [],
      causes: [cause('sortie', 'Sortie', 'Sortie le 30/11/2026')],
    },
  ]
  const total = { total_brut: '780.00', avantages: '390.00', total_retenues: '148.20' }
  return {
    mois: '2026-12',
    etat: 'en_cours',
    modifiable: true,
    habituelle: true,
    enregistre: false,
    references: ['2026-11', '2026-10'],
    rapport: {
      mois: '2026-12',
      reference: '2026-11',
      totaux: {
        avant: { agents: 3, ...total, net: '2131.50' },
        apres: { agents: 2, ...total, net: '2201.80' },
      },
      rapprochement: {
        entree: { agents: 0, ecart: '0.00' },
        sortie: { agents: 1, ecart: '-87.90' },
        variation: { agents: 1, ecart: '158.20' },
      },
      inchanges: 1,
      incomplets: [],
      nombre: 2,
      anomalies: 1,
      a_justifier: 1,
      agents,
    },
    ...extra,
  }
}

const lisible = (texte: string) => texte.replace(/[  ]/g, ' ')

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', 'paie.view_calcul', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

async function monter(recu: Controle = controle()) {
  vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([
    { id: 2, mois: '2026-12', etat: 'en_cours', etat_libelle: 'En cours' } as PeriodePaie,
    { id: 1, mois: '2026-11', etat: 'cloturee', etat_libelle: 'Clôturée' } as PeriodePaie,
  ])
  vi.mocked(referentiels.fetchUnites).mockResolvedValue([])
  vi.mocked(api.fetchControle).mockResolvedValue(recu)
  const wrapper = mount(ControleTable, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

type Wrapper = Awaited<ReturnType<typeof monter>>
const lire = (w: Wrapper, nom: string) => lisible(w.get(`[data-test="${nom}"]`).text())
const choisir = async (w: Wrapper, nom: string, valeur: string | null) => {
  const select = w.findAllComponents(Select).find((s) => s.attributes('data-test') === nom)!
  select.vm.$emit('update:modelValue', valeur)
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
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

describe('Paie › État de contrôle', () => {
  it('compares the month in progress with the one before', async () => {
    signIn()
    const wrapper = await monter()
    expect(api.fetchControle).toHaveBeenCalledWith('2026-12', null)
    expect(lire(wrapper, 'controle-etat')).toContain('1 écart sans cause enregistrée')
    expect(lire(wrapper, 'controle-total-net')).toMatch(/2 131,50\s*2 201,80\s*\+70,30/)
    expect(lire(wrapper, 'controle-total-agents')).toContain('−1')
    expect(lire(wrapper, 'controle-rapprochement')).toContain('−87,90')
    const lignes = lire(wrapper, 'controle-ecarts')
    for (const attendu of ['Banza Alice', '+158,20', 'Grade GA → GB', 'Sortie le 30/11/2026'])
      expect(lignes).toContain(attendu)
    await wrapper.get('[data-test="controle-ecarts"] tbody button').trigger('click')
    const rubriques = lire(wrapper, 'controle-rubriques')
    for (const attendu of ['Salaire de base', '+220,00', 'CNSS', '−11,00', 'Changement de grade'])
      expect(rubriques).toContain(attendu)
  })

  it('filters on screen, and sends the same filters for the files', async () => {
    signIn()
    const wrapper = await monter()
    await wrapper.get('[data-test="controle-voir-anomalies"]').trigger('click')
    expect(lire(wrapper, 'controle-ecarts')).not.toContain('Kalala Jean')
    vi.mocked(api.fetchControleFichier).mockResolvedValue({ nom: 'x.pdf', contenu: new Blob() })
    await wrapper.get('[data-test="controle-pdf"]').trigger('click')
    await flushPromises()
    expect(api.fetchControleFichier).toHaveBeenCalledWith('pdf', '2026-12', null, {
      unite: null,
      cause: 'anomalies',
      minimum: null,
    })
    expect(http.telecharger).toHaveBeenCalledOnce()
    await choisir(wrapper, 'controle-cause', 'sortie')
    expect(lire(wrapper, 'controle-ecarts')).not.toContain('Banza Alice')
    expect(api.fetchControle).toHaveBeenCalledOnce()
  })

  it('justifies an anomaly, then withdraws it', async () => {
    signIn('paie.justifier_ecarts')
    const wrapper = await monter()
    expect(wrapper.findAll('[data-test="controle-justifier"]')).toHaveLength(1)
    await wrapper.get('[data-test="controle-justifier"]').trigger('click')
    const form = wrapper.get('[data-test="justification-dialog"] form')

    vi.mocked(api.justifierEcart).mockRejectedValueOnce(
      new ApiError(400, 'Refus', { motif: ['10 caractères au moins.'] }),
    )
    await wrapper.get('[data-test="justification-motif"]').setValue('Erreur')
    await form.trigger('submit')
    await flushPromises()
    expect(lire(wrapper, 'justification-erreur')).toContain('10 caractères')

    vi.mocked(api.justifierEcart).mockResolvedValue({ ...ECRITE, valable: true })
    await wrapper.get('[data-test="justification-motif"]').setValue(MOTIF)
    await form.trigger('submit')
    await flushPromises()
    expect(api.justifierEcart).toHaveBeenLastCalledWith({
      mois: '2026-12',
      agent: 1,
      cause: 'grade',
      motif: MOTIF,
    })
    expect(lire(wrapper, 'controle-justification')).toContain('Ilunga Rose')
    expect(lire(wrapper, 'controle-etat')).toContain('1 écart justifié par écrit')

    vi.mocked(api.retirerJustification).mockResolvedValue()
    await wrapper.get('[data-test="controle-justifier"]').trigger('click')
    await wrapper.get('[data-test="justification-retirer"]').trigger('click')
    await flushPromises()
    expect(api.retirerJustification).toHaveBeenCalledWith(7)
    expect(lire(wrapper, 'controle-etat')).toContain('1 écart sans cause enregistrée')
  })

  it('counts a justification whose anomaly changed as missing', async () => {
    signIn('paie.justifier_ecarts')
    const recu = controle()
    recu.rapport!.agents[0]!.causes[0]!.justification = { ...ECRITE, valable: false }
    const wrapper = await monter(recu)
    expect(lire(wrapper, 'controle-etat')).toContain('1 écart sans cause enregistrée')
    expect(lire(wrapper, 'controle-justification')).toContain('à justifier à nouveau')
    await wrapper.get('[data-test="controle-justifier"]').trigger('click')
    expect(wrapper.find('[data-test="justification-perimee"]').exists()).toBe(true)
  })

  it('offers no justification to a reader, nor on a submitted month', async () => {
    signIn()
    let wrapper = await monter()
    expect(wrapper.find('[data-test="controle-justifier"]').exists()).toBe(false)
    wrapper.unmount()
    signIn('paie.justifier_ecarts')
    const recu = controle({ enregistre: true, modifiable: false })
    recu.rapport!.agents[0]!.causes[0]!.justification = { ...ECRITE, valable: true }
    wrapper = await monter(recu)
    expect(wrapper.find('[data-test="controle-justifier"]').exists()).toBe(false)
    expect(lire(wrapper, 'controle-etat')).toContain('il ne change plus')
  })

  it('compares with another month, for information', async () => {
    signIn('paie.justifier_ecarts')
    const wrapper = await monter()
    vi.mocked(api.fetchControle).mockResolvedValue(
      controle({ habituelle: false, modifiable: false }),
    )
    await choisir(wrapper, 'controle-reference', '2026-10')
    expect(api.fetchControle).toHaveBeenLastCalledWith('2026-12', '2026-10')
    expect(lire(wrapper, 'controle-etat')).toContain('pour information')
    expect(wrapper.find('[data-test="controle-justifier"]').exists()).toBe(false)
  })

  it('says when there is nothing to compare, and why it could not load', async () => {
    signIn()
    const wrapper = await monter(controle({ rapport: null, references: [] }))
    expect(lire(wrapper, 'controle-sans-reference')).toContain('Rien à comparer')
    vi.mocked(api.fetchControle).mockRejectedValue(new ApiError(400, 'Refus', { mois: ['Non.'] }))
    await choisir(wrapper, 'controle-mois', '2026-11')
    expect(lire(wrapper, 'controle-error')).toContain('Non.')
  })
})
