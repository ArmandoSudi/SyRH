import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'

import * as api from '@/features/paie/api/etats'
import type { EtatPaie, RangEtat } from '@/features/paie/api/etats'
import * as http from '@/shared/utils/http'
import { ApiError } from '@/shared/utils/http'

import EtatsTable from '../EtatsTable.vue'

// PrimeVue's Select and paginator ask for it.
window.matchMedia ??= (query: string) =>
  ({
    matches: false,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
  }) as unknown as MediaQueryList

vi.mock('@/features/paie/api/etats', async (original) => ({
  ...(await original<typeof api>()),
  fetchEtats: vi.fn<typeof api.fetchEtats>(),
  fetchEtat: vi.fn<typeof api.fetchEtat>(),
  fetchEtatFichier: vi.fn<typeof api.fetchEtatFichier>(),
}))

const ETATS = [
  ['livre', 'Livre de paie'],
  ['journal', 'Journal de paie'],
  ['recapitulatif', 'Récapitulatif'],
  ['cnss', 'Déclaration CNSS'],
  ['dgi', 'Déclaration DGI'],
  ['inpp', 'Déclaration INPP'],
  ['onem', 'Déclaration ONEM'],
  ['banques', 'Retenues pour prêts bancaires'],
].map(([code, libelle], n) => ({
  code: code!,
  libelle: libelle!,
  declaration: n > 2 && n < 7,
  par_banque: n === 7,
}))

const ligne = (...valeurs: RangEtat['valeurs']): RangEtat => ({ genre: 'ligne', valeurs })
const titre = (texte: string): RangEtat => ({ genre: 'titre', valeurs: [texte] })
const etat = (rangs: RangEtat[], extra: Partial<EtatPaie> = {}): EtatPaie => ({
  code: 'journal',
  banques: [],
  libelle: 'Journal de paie',
  mois: '2026-11',
  provisoire: false,
  avis: [],
  tableaux: [
    {
      titre: 'Par agent, en USD',
      colonnes: [
        { libelle: 'Agent', genre: 'texte' },
        { libelle: 'Jours', genre: 'nombre' },
        { libelle: 'Taux', genre: 'taux' },
        { libelle: 'Net', genre: 'montant' },
      ],
      rangs,
    },
  ],
  ...extra,
})
const RANGS: RangEtat[] = [
  titre('Comptabilité'),
  ligne('Banza Élise', 26, '2.50', '1021.80'),
  ligne('Dikembe Paul', 9, null, '-57.90'),
  { genre: 'sous_total', valeurs: ['2 agents', 35, null, '963.90'] },
  titre('Logistique'),
  ligne('Eale Jeanne', 26, '2.00', 'à renseigner'),
  { genre: 'total', valeurs: ['Total', 61, null, '963.90'] },
]

async function monter(recu = etat(RANGS)) {
  vi.mocked(api.fetchEtat).mockResolvedValue(recu)
  const wrapper = mount(EtatsTable, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}
type Page = Awaited<ReturnType<typeof monter>>
const textes = (w: Page, test: string) =>
  w.findAll(`[data-test="${test}"]`).map((e) => e.text().replace(/\s+/g, ' '))

describe('EtatsTable', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.fetchEtats).mockResolvedValue({
      etats: ETATS,
      mois: [
        { mois: '2026-12', provisoire: true },
        { mois: '2026-11', provisoire: false },
      ],
    })
  })

  it('offers the months with figures and the eight documents', async () => {
    const wrapper = await monter()
    const [mois, code] = wrapper.findAllComponents(Select)
    expect(mois!.props('options')).toEqual([
      { value: '2026-12', label: 'Décembre 2026 (provisoire)' },
      { value: '2026-11', label: 'Novembre 2026' },
    ])
    const groupes = code!.props('options') as { label: string; items: unknown[] }[]
    expect(groupes.map((g) => [g.label, g.items.length])).toEqual([
      ['Registres', 3],
      ['Déclarations', 4],
      ['Banques', 1],
    ])
    expect(api.fetchEtat).toHaveBeenCalledWith('journal', '2026-12', null)
  })

  it('writes each kind of value', async () => {
    const wrapper = await monter()
    expect(textes(wrapper, 'etat-titre')).toEqual(['Comptabilité', 'Logistique'])
    expect(textes(wrapper, 'etat-ligne')).toEqual([
      'Banza Élise262,5 %1 021,80',
      'Dikembe Paul9−57,90',
      'Eale Jeanne262 %à renseigner',
    ])
    expect(textes(wrapper, 'etat-total')).toEqual(['Total61963,90'])
  })

  it('says what is provisional, missing, and to copy', async () => {
    const wrapper = await monter(etat(RANGS, { provisoire: true, avis: ['Taux non renseigné.'] }))
    expect(wrapper.find('[data-test="etats-provisoire"]').exists()).toBe(true)
    expect(textes(wrapper, 'etats-avis')).toEqual(['Taux non renseigné.'])
    expect(wrapper.find('[data-test="etats-note"]').exists()).toBe(false)
    wrapper.findAllComponents(Select)[1]!.vm.$emit('update:modelValue', 'cnss')
    await flushPromises()
    expect(api.fetchEtat).toHaveBeenLastCalledWith('cnss', '2026-12', null)
    expect(wrapper.find('[data-test="etats-note"]').exists()).toBe(true)
  })

  it('searches a line or a whole group, without the totals', async () => {
    const wrapper = await monter()
    const champ = wrapper.find('[data-test="etats-recherche"]')
    await champ.setValue('elise')
    expect(textes(wrapper, 'etat-titre')).toEqual(['Comptabilité'])
    expect(textes(wrapper, 'etat-ligne')).toHaveLength(1)
    expect(textes(wrapper, 'etat-sous_total')).toEqual([])
    await champ.setValue('compta')
    expect(textes(wrapper, 'etat-ligne')).toHaveLength(2)
    expect(textes(wrapper, 'etat-sous_total')).toHaveLength(1)
    expect(textes(wrapper, 'etat-total')).toEqual([])
    await champ.setValue('personne')
    expect(wrapper.find('[data-test="etat-vide"]').exists()).toBe(true)
  })

  it('shows a long document by pages, each saying its group', async () => {
    const lignes = Array.from({ length: 60 }, (_, n) => ligne(`Agent ${n}`, 26, null, '1.00'))
    const wrapper = await monter(etat([titre('Comptabilité'), ...lignes]))
    expect(textes(wrapper, 'etat-ligne')).toHaveLength(49)
    await wrapper.find('.p-paginator-next').trigger('click')
    expect(textes(wrapper, 'etat-titre')).toEqual(['Comptabilité (suite)'])
    expect(textes(wrapper, 'etat-ligne')).toHaveLength(11)
  })

  it('downloads both files, and says why when it cannot', async () => {
    const fichier = { nom: 'journal.pdf', contenu: new Blob() } as unknown as http.Fichier
    vi.mocked(api.fetchEtatFichier).mockResolvedValue(fichier)
    const telecharger = vi.spyOn(http, 'telecharger').mockImplementation(() => {})
    const wrapper = await monter()
    for (const format of ['pdf', 'excel'] as const) {
      await wrapper.find(`[data-test="etats-${format}"]`).trigger('click')
      await flushPromises()
      expect(api.fetchEtatFichier).toHaveBeenLastCalledWith('journal', '2026-12', format, null)
    }
    expect(telecharger).toHaveBeenCalledTimes(2)
    vi.mocked(api.fetchEtatFichier).mockRejectedValue(
      new ApiError(400, 'Refusé', { mois: ['Rejetée.'] }),
    )
    await wrapper.find('[data-test="etats-pdf"]').trigger('click')
    await flushPromises()
    expect(textes(wrapper, 'etats-refus')).toEqual(['Rejetée.'])
  })

  it('shows one bank at a time, the first one unless another is chosen', async () => {
    const banques = [
      { id: 2, libelle: 'B2 — Banque B2' },
      { id: 3, libelle: 'B3 — Banque B3' },
    ]
    const fichier = { nom: 'b3.pdf', contenu: new Blob() } as unknown as http.Fichier
    vi.mocked(api.fetchEtatFichier).mockResolvedValue(fichier)
    vi.spyOn(http, 'telecharger').mockImplementation(() => {})
    const wrapper = await monter(etat(RANGS, { code: 'banques', banques }))
    expect(wrapper.find('[data-test="etats-banque"]').exists()).toBe(false)
    wrapper.findAllComponents(Select)[1]!.vm.$emit('update:modelValue', 'banques')
    await flushPromises()
    expect(api.fetchEtat).toHaveBeenLastCalledWith('banques', '2026-12', null)
    const choix = wrapper.findAllComponents(Select)[2]!
    expect(choix.props('modelValue')).toBe(2)
    expect(wrapper.find('[data-test="etats-note-banque"]').exists()).toBe(true)
    choix.vm.$emit('update:modelValue', 3)
    await flushPromises()
    expect(api.fetchEtat).toHaveBeenLastCalledWith('banques', '2026-12', 3)
    await wrapper.find('[data-test="etats-pdf"]').trigger('click')
    await flushPromises()
    expect(api.fetchEtatFichier).toHaveBeenLastCalledWith('banques', '2026-12', 'pdf', 3)
    wrapper.findAllComponents(Select)[0]!.vm.$emit('update:modelValue', '2026-11')
    await flushPromises()
    expect(api.fetchEtat).toHaveBeenLastCalledWith('banques', '2026-11', null)
  })

  it('says when no month has figures, or when a document is refused', async () => {
    vi.mocked(api.fetchEtat).mockRejectedValue(new ApiError(400, 'Refusé', { mois: ['Rejetée.'] }))
    let wrapper = mount(EtatsTable, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(textes(wrapper as Page, 'etats-error')[0]).toContain('Rejetée.')
    vi.mocked(api.fetchEtats).mockResolvedValue({ etats: ETATS, mois: [] })
    wrapper = mount(EtatsTable, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(wrapper.find('[data-test="etats-sans-mois"]').exists()).toBe(true)
  })
})
