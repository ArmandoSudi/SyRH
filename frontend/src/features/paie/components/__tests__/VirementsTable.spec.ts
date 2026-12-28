import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as periodesApi from '@/features/paie/api/periodes'
import type { PeriodePaie } from '@/features/paie/api/periodes'
import * as api from '@/features/paie/api/virements'
import type { LigneOrdre, Virements } from '@/features/paie/api/virements'
import * as http from '@/shared/utils/http'
import { ApiError } from '@/shared/utils/http'

import VirementsTable from '../VirementsTable.vue'

vi.mock('@/features/paie/api/virements')
vi.mock('@/features/paie/api/periodes')
vi.mock('@/shared/utils/http', async (original) => ({
  ...(await original<typeof http>()),
  telecharger: vi.fn<typeof http.telecharger>(),
}))

// The figures of T1 of validation.md, once Eve's account is validated.
const fleuve = { banque: 1, code: 'BCF', nom: 'Banque du Fleuve' }
const kinshasa = { banque: 2, code: 'BIK', nom: 'Banque de Kinshasa' }
const paiement = (agent: number, agent_nom: string, montant: string) => ({
  bulletin: agent,
  agent,
  matricule: `M${agent}`,
  agent_nom,
  montant,
})
const virements = (extra: Partial<Virements> = {}): Virements => ({
  mois: '2026-11',
  etat: 'cloturee',
  empechement: '',
  etat_du_mois: {
    jour: '2026-12-16',
    net: { agents: 5, montant: '5425.40' },
    vire: { agents: 3, montant: '3223.60' },
    a_payer: { agents: 1, montant: '1180.00' },
    ecarte: { agents: 1, montant: '1021.80' },
    nuls: 0,
    banques: [{ ...kinshasa, agents: 1, montant: '1180.00' }],
    virements: [
      { ...paiement(5, 'Eve', '1180.00'), banque_code: 'BIK', numero_compte: '777-05', avis: '' },
    ],
    ecartes: [
      {
        ...paiement(4, 'Dan', '1021.80'),
        motif: 'sans_compte',
        motif_libelle: 'Aucun compte bancaire',
        detail: '',
      },
    ],
  },
  ordres: [
    {
      id: 8,
      numero: 1,
      jour: '2026-12-15',
      le: '2026-12-15T09:00:00Z',
      auteur: 'Ilunga Rose',
      agents: 3,
      montant: '3223.60',
      banques: [
        { ...fleuve, agents: 2, montant: '2201.80', retours: 0 },
        { ...kinshasa, agents: 1, montant: '1021.80', retours: 0 },
      ],
    },
  ],
  ...extra,
})
const ligneOrdre = (retour: LigneOrdre['retour'] = null): LigneOrdre => ({
  id: 31,
  agent: 1,
  matricule: 'M1',
  agent_nom: 'Ann',
  banque: 1,
  banque_code: 'BCF',
  numero_compte: '00012-01',
  montant: '1021.80',
  retour,
})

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

async function monter(recu = virements(), ...permissions: string[]) {
  signIn('paie.view_ordrevirement', ...permissions)
  vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([
    { id: 2, mois: '2026-12', etat: 'en_cours', etat_libelle: 'En cours' } as PeriodePaie,
    { id: 1, mois: '2026-11', etat: 'cloturee', etat_libelle: 'Clôturée' } as PeriodePaie,
  ])
  vi.mocked(api.fetchVirements).mockResolvedValue(recu)
  const wrapper = mount(VirementsTable, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}
const lisible = (texte: string) => texte.replace(/[\u00a0\u202f]/g, ' ')
const CREER = 'paie.creer_virement'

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

describe('Paie › Virements', () => {
  it('opens on the last closed month and shows where the money is', async () => {
    const wrapper = await monter()
    const lire = (nom: string) => lisible(wrapper.get(`[data-test="${nom}"]`).text())
    expect(api.fetchVirements).toHaveBeenCalledWith('2026-11')
    for (const [cle, montant] of [
      ['net', '5 425,40'],
      ['vire', '3 223,60'],
      ['a_payer', '1 180,00'],
      ['ecarte', '1 021,80'],
    ])
      expect(lire(`virements-total-${cle}`)).toContain(montant)
    expect(lire('virements-ecartes')).toContain('Aucun compte bancaire')
    expect(lire('virements-a-faire')).toContain('777-05')
    expect(lire('virements-ordre')).toContain('Banque du Fleuve (BCF) : 2 201,80 USD, 2 agents')
    expect(wrapper.find('[data-test="virements-creer"]').exists()).toBe(false)
    await wrapper.get('[data-test="virements-vers-comptes"]').trigger('click')
    expect(wrapper.emitted('comptes')).toHaveLength(1)
  })

  it('makes an order with what was read, and reloads after a refusal', async () => {
    const wrapper = await monter(virements(), CREER)
    const bouton = wrapper.get('[data-test="virements-creer"]')
    expect(bouton.text()).toContain('complémentaire')
    await bouton.trigger('click')
    expect(lisible(wrapper.get('[data-test="virements-confirmation"]').text())).toContain(
      '1 180,00 USD',
    )
    vi.mocked(api.creerOrdre).mockRejectedValueOnce(
      new ApiError(400, 'Refusé', { non_field_errors: ['Les virements à faire ont changé.'] }),
    )
    await wrapper.get('[data-test="virements-confirmer"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="virements-refus"]').text()).toContain('ont changé')
    expect(api.fetchVirements).toHaveBeenCalledTimes(2)
    vi.mocked(api.creerOrdre).mockResolvedValueOnce({ id: 9, numero: 2 })
    await wrapper.get('[data-test="virements-confirmer"]').trigger('click')
    await flushPromises()
    expect(api.creerOrdre).toHaveBeenLastCalledWith('2026-11', { agents: 1, montant: '1180.00' })
    expect(wrapper.find('[data-test="virements-confirmation"]').exists()).toBe(false)
  })

  it('makes no order before the month is closed', async () => {
    const wrapper = await monter(
      virements({ etat: 'en_cours', empechement: "Le mois n'est pas clôturé.", ordres: [] }),
      CREER,
    )
    expect(wrapper.get('[data-test="virements-empechement"]').text()).toContain('pas clôturé')
    expect(wrapper.find('[data-test="virements-creer"]').exists()).toBe(false)
  })

  it('downloads the file of a bank', async () => {
    const wrapper = await monter()
    vi.mocked(api.fetchFichierBanque).mockResolvedValue({ nom: 'x.xlsx', contenu: new Blob() })
    await wrapper.findAll('[data-test="ordre-fichier"]')[1]!.trigger('click')
    await flushPromises()
    expect(api.fetchFichierBanque).toHaveBeenCalledWith(8, 2)
    expect(http.telecharger).toHaveBeenCalledOnce()
  })

  it('marks a returned transfer, then undoes it', async () => {
    const wrapper = await monter(virements(), 'paie.signaler_retour')
    vi.mocked(api.fetchLignesOrdre).mockResolvedValueOnce({ lignes: [ligneOrdre()] })
    await wrapper.get('[data-test="ordre-ouvrir"]').trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="retour-ouvrir"]').trigger('click')
    const envoyer = async (motif: string) => {
      await wrapper.get('[data-test="retour-motif"]').setValue(motif)
      await wrapper.get('form.retour').trigger('submit')
      await flushPromises()
    }
    vi.mocked(api.signalerRetour).mockRejectedValueOnce(
      new ApiError(400, 'Refusé', { motif: ['Écrivez le motif.'] }),
    )
    await envoyer('court')
    expect(wrapper.get('[data-test="retour-refus"]').text()).toContain('Écrivez le motif.')
    vi.mocked(api.signalerRetour).mockResolvedValueOnce()
    vi.mocked(api.fetchLignesOrdre).mockResolvedValue({
      lignes: [
        ligneOrdre({
          motif: 'Compte clôturé.',
          le: '2026-12-16T09:00:00Z',
          par: 'Mbuyi Jean',
          annulable: true,
        }),
      ],
    })
    await envoyer(' Compte clôturé. ')
    expect(api.signalerRetour).toHaveBeenLastCalledWith(31, 'Compte clôturé.')
    expect(wrapper.get('[data-test="ordre-retour"]').text()).toContain('Compte clôturé.')
    expect(api.fetchVirements).toHaveBeenCalledTimes(2)
    vi.mocked(api.annulerRetour).mockResolvedValue()
    await wrapper.get('[data-test="retour-annuler"]').trigger('click')
    await flushPromises()
    expect(api.annulerRetour).toHaveBeenCalledWith(31)
  })

  it('only reads without the right to mark a return', async () => {
    const wrapper = await monter()
    vi.mocked(api.fetchLignesOrdre).mockResolvedValue({ lignes: [ligneOrdre()] })
    await wrapper.get('[data-test="ordre-ouvrir"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="ordre-lignes"]').text()).toContain('00012-01')
    expect(wrapper.find('[data-test="retour-ouvrir"]').exists()).toBe(false)
  })
})
