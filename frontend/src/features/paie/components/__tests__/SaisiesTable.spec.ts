import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AutoComplete from 'primevue/autocomplete'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as periodesApi from '@/features/paie/api/periodes'
import type { PeriodePaie } from '@/features/paie/api/periodes'
import * as api from '@/features/paie/api/saisies'
import type { ElementsMois, SaisiePaie } from '@/features/paie/api/saisies'
import { ApiError } from '@/shared/utils/http'

import SaisiesTable from '../SaisiesTable.vue'

vi.mock('@/features/paie/api/periodes')
vi.mock('@/features/paie/api/saisies')

globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}
window.matchMedia ??= (query: string) =>
  ({
    matches: false,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  }) as unknown as MediaQueryList

const PRIME: SaisiePaie = {
  id: 1,
  agent: 7,
  matricule: 'ARPTC/0011/2022',
  agent_nom: 'Kabeya Olivier',
  rubrique: 3,
  rubrique_code: 'PRX',
  rubrique_libelle: 'Gratification',
  nature: 'gain',
  mode_calcul: 'montant_saisi',
  montant: '100.00',
  quantite: null,
  taux_unitaire: null,
  motif: 'Décision du DG',
  total: '100.00',
}
const JOURS: SaisiePaie = {
  ...PRIME,
  id: 2,
  agent: 8,
  matricule: 'ARPTC/0012/2022',
  agent_nom: 'Ngoy Béatrice',
  rubrique: 4,
  rubrique_code: 'JRS',
  rubrique_libelle: 'Indemnité de mission',
  mode_calcul: 'quantite_taux',
  montant: null,
  quantite: '3.00',
  taux_unitaire: '12.50',
  motif: 'Mission à Matadi',
  total: '37.50',
}
const rubrique = (s: SaisiePaie) => ({
  id: s.rubrique,
  code: s.rubrique_code,
  libelle: s.rubrique_libelle,
  nature: s.nature,
  mode_calcul: s.mode_calcul,
})
const total = (s: SaisiePaie) => ({ ...rubrique(s), saisies: 1, montant: s.total })
const ELEMENTS: ElementsMois = {
  mois: '2026-12',
  blocage: '',
  saisies: [PRIME, JOURS],
  totaux: [total(PRIME), total(JOURS)],
  rubriques: [rubrique(PRIME), rubrique(JOURS)],
}
const mois = (nom: string, etat: PeriodePaie['etat'], etat_libelle: string) =>
  ({ id: 1, mois: nom, etat, etat_libelle }) as PeriodePaie

async function monter(permissions = ['paie.view_saisiepaie', 'paie.saisir_elements']) {
  useAuthStore().user = { permissions } as never
  const wrapper = mount(SaisiesTable, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof monter>>
const lisible = (texte: string) => texte.replace(/[  ]/g, ' ')
const texteDe = (w: Wrapper, nom: string) => lisible(w.get(`[data-test="${nom}"]`).text())
const lignes = (w: Wrapper) =>
  w.findAll('[data-test="elements"] tbody tr').map((r) => lisible(r.text()))
const choisir = async (w: Wrapper, nom: string, valeur: unknown) => {
  const select = w.findAllComponents(Select).find((s) => s.attributes('data-test') === nom)!
  select.vm.$emit('update:modelValue', valeur)
  await flushPromises()
}
const nombre = (w: Wrapper, nom: string, valeur: number) =>
  w
    .findAllComponents(InputNumber)
    .find((n) => n.attributes('data-test') === nom)!
    .vm.$emit('update:modelValue', valeur)

beforeEach(() => {
  document.body.innerHTML = ''
  setActivePinia(createPinia())
  vi.resetAllMocks()
  vi.mocked(periodesApi.fetchPeriodes).mockResolvedValue([
    mois('2026-12', 'en_cours', 'En cours'),
    mois('2026-11', 'cloturee', 'Clôturée'),
  ])
  vi.mocked(api.fetchElements).mockResolvedValue(ELEMENTS)
})

describe('SaisiesTable', () => {
  it('lists the entries of the month in progress with the total of each item', async () => {
    const wrapper = await monter()
    expect(api.fetchElements).toHaveBeenCalledWith('2026-12')
    expect(lignes(wrapper)).toHaveLength(2)
    expect(lignes(wrapper)[1]).toContain('12,50')
    expect(lignes(wrapper)[1]).toContain('37,50')
    expect(texteDe(wrapper, 'elements-total-PRX')).toBe('100,00 USD')
  })

  it('searches and filters by item', async () => {
    const wrapper = await monter()
    await wrapper.get('[data-test="elements-search"]').setValue('beatrice matadi')
    expect(lignes(wrapper)).toHaveLength(1)
    expect(lignes(wrapper)[0]).toContain('Ngoy')
    await choisir(wrapper, 'elements-rubrique', 'PRX')
    expect(lignes(wrapper)[0]).toContain('Aucune saisie ne correspond')
    await wrapper.get('[data-test="elements-search"]').setValue('')
    expect(lignes(wrapper)[0]).toContain('Kabeya')
  })

  it('adds the same entry for several agents', async () => {
    vi.mocked(api.ajouterSaisie).mockResolvedValue({ saisies: 2 })
    const wrapper = await monter()
    await wrapper.get('[data-test="elements-ajouter"]').trigger('click')
    expect(wrapper.find('[data-test="saisie-montant"]').exists()).toBe(false)
    await choisir(wrapper, 'saisie-rubrique', 4)
    wrapper.getComponent(AutoComplete).vm.$emit('update:modelValue', [{ id: 7 }, { id: 8 }])
    nombre(wrapper, 'saisie-quantite', 1.5)
    nombre(wrapper, 'saisie-taux', 3.35)
    await flushPromises()
    expect(texteDe(wrapper, 'saisie-total')).toBe('Soit 5,03 USD par agent.')
    expect(texteDe(wrapper, 'saisie-plusieurs')).toContain('2 agents')
    await wrapper.get('[data-test="saisie-motif"]').setValue(' Mission ')
    await wrapper.get('[data-test="saisie-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.ajouterSaisie).toHaveBeenCalledWith({
      mois: '2026-12',
      rubrique: 4,
      agents: [7, 8],
      montant: null,
      quantite: 1.5,
      taux_unitaire: 3.35,
      motif: 'Mission',
    })
    expect(api.fetchElements).toHaveBeenCalledTimes(2)
  })

  it('corrects an entry and shows each refusal on its field', async () => {
    vi.mocked(api.corrigerSaisie).mockRejectedValue(
      new ApiError(400, 'Refusé', { montant: ['Indiquez un nombre supérieur à zéro.'] }),
    )
    const wrapper = await monter()
    await wrapper.get('[data-test="elements-corriger"]').trigger('click')
    expect(texteDe(wrapper, 'saisie-dialog')).toContain('Gratification, Kabeya Olivier')
    expect(wrapper.find('[data-test="saisie-agents"]').exists()).toBe(false)
    nombre(wrapper, 'saisie-montant', 0)
    await wrapper.get('[data-test="saisie-dialog"] form').trigger('submit')
    await flushPromises()
    expect(api.corrigerSaisie).toHaveBeenCalledWith(1, {
      montant: 0,
      quantite: null,
      taux_unitaire: null,
      motif: 'Décision du DG',
    })
    expect(texteDe(wrapper, 'saisie-dialog')).toContain('supérieur à zéro')
  })

  it('removes an entry once confirmed', async () => {
    const wrapper = await monter()
    await wrapper.get('[data-test="elements-retirer"]').trigger('click')
    expect(texteDe(wrapper, 'retirer-dialog')).toContain('100,00 USD')
    expect(api.retirerSaisie).not.toHaveBeenCalled()
    await wrapper.get('[data-test="retirer-confirmer"]').trigger('click')
    await flushPromises()
    expect(api.retirerSaisie).toHaveBeenCalledWith(1)
    expect(wrapper.find('[data-test="retirer-dialog"]').exists()).toBe(false)
  })

  it('has no button for a reader, nor in a month that takes no change', async () => {
    const boutons = (w: Wrapper) =>
      ['ajouter', 'corriger', 'retirer'].filter((b) =>
        w.find(`[data-test="elements-${b}"]`).exists(),
      )
    let wrapper = await monter(['paie.view_saisiepaie'])
    expect(boutons(wrapper)).toEqual([])
    wrapper.unmount()
    vi.mocked(api.fetchElements).mockResolvedValue({
      ...ELEMENTS,
      blocage: 'La clôture de ce mois est en cours de validation.',
    })
    wrapper = await monter()
    expect(boutons(wrapper)).toEqual([])
    expect(texteDe(wrapper, 'elements-blocage')).toContain('en cours de validation')
    expect(lignes(wrapper)).toHaveLength(2)
  })

  it('shows what stops the page', async () => {
    vi.mocked(api.fetchElements).mockRejectedValue(new ApiError(500, 'Indisponible'))
    const wrapper = await monter()
    expect(texteDe(wrapper, 'elements-error')).toContain('Indisponible')
  })
})
