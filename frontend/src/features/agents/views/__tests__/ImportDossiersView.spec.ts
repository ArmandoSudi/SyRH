import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import * as api from '@/features/agents/api/importation'

import ImportDossiersView from '../ImportDossiersView.vue'

vi.mock('@/features/agents/api/importation', async (original) => ({
  ...(await original<typeof import('@/features/agents/api/importation')>()),
  verifierImport: vi.fn<typeof api.verifierImport>(),
  importer: vi.fn<typeof api.importer>(),
  fetchHistorique: vi.fn<typeof api.fetchHistorique>(),
}))

const COMPTES = {
  agents: 2,
  coordonnees: 1,
  contrats: 2,
  affectations: 2,
  classements: 2,
  conjoints: 1,
  enfants: 3,
}
const PROPRE: api.ResultatImport = { comptes: COMPTES, erreurs: [], enregistre: false }
const ERREURS: api.ResultatImport = {
  comptes: { ...COMPTES, agents: 1 },
  erreurs: [
    { feuille: 'Agents', ligne: 3, colonne: 'Sexe', message: 'Sexe inconnu : M ou F.' },
    {
      feuille: 'Enfants',
      ligne: 2,
      colonne: '',
      message: "Non vérifiée : l'agent AR/1 est refusé.",
    },
  ],
  enregistre: false,
}

async function mounted() {
  const wrapper = mount(ImportDossiersView, {
    global: { plugins: [PrimeVue, ToastService] },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

async function choisir(wrapper: Awaited<ReturnType<typeof mounted>>, name = 'dossiers.xlsx') {
  const input = wrapper.get('[data-test="import-fichier"]').element as HTMLInputElement
  Object.defineProperty(input, 'files', { value: [new File(['x'], name)], configurable: true })
  await wrapper.get('[data-test="import-fichier"]').trigger('change')
}

const disabled = (wrapper: Awaited<ReturnType<typeof mounted>>, test: string) =>
  wrapper.get(`[data-test="${test}"]`).attributes('disabled') !== undefined

describe('ImportDossiersView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.fetchHistorique).mockResolvedValue([])
  })

  it('offers the template and keeps Importer off until a clean check', async () => {
    vi.mocked(api.verifierImport).mockResolvedValue(PROPRE)
    const wrapper = await mounted()
    expect(wrapper.get('[data-test="import-modele"]').attributes('href')).toBe(api.MODELE_URL)
    expect(disabled(wrapper, 'import-verifier')).toBe(true)
    await choisir(wrapper)
    expect(disabled(wrapper, 'import-importer')).toBe(true)
    await wrapper.get('[data-test="import-verifier"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="import-pret"]').text()).toContain('peut être importé')
    expect(wrapper.get('[data-test="import-comptes"]').text()).toContain('Enfants')
    expect(disabled(wrapper, 'import-importer')).toBe(false)
    await choisir(wrapper, 'autre.xlsx') // another file must be checked again
    expect(disabled(wrapper, 'import-importer')).toBe(true)
  })

  it('lists the errors by sheet, row and column', async () => {
    vi.mocked(api.verifierImport).mockResolvedValue(ERREURS)
    const wrapper = await mounted()
    await choisir(wrapper)
    await wrapper.get('[data-test="import-verifier"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="import-erreurs-titre"]').text()).toContain(
      '2 erreurs à corriger',
    )
    const rows = wrapper.findAll('[data-test="import-erreurs"] tbody tr')
    expect(rows.map((r) => r.text())).toEqual([
      'Agents3SexeSexe inconnu : M ou F.',
      "Enfants2—Non vérifiée : l'agent AR/1 est refusé.",
    ])
    expect(disabled(wrapper, 'import-importer')).toBe(true)
  })

  it('shows a refused file, then imports a clean one and refreshes the history', async () => {
    vi.mocked(api.verifierImport).mockRejectedValueOnce(new Error('Le fichier dépasse 5 Mo.'))
    const wrapper = await mounted()
    await choisir(wrapper)
    await wrapper.get('[data-test="import-verifier"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="import-erreur"]').text()).toBe('Le fichier dépasse 5 Mo.')

    vi.mocked(api.verifierImport).mockResolvedValue(PROPRE)
    vi.mocked(api.importer).mockResolvedValue({ ...PROPRE, enregistre: true })
    vi.mocked(api.fetchHistorique).mockResolvedValue([
      {
        id: 1,
        nom_fichier: 'dossiers.xlsx',
        date: '2026-11-29T10:00:00Z',
        auteur: 'drh',
        comptes: COMPTES,
      },
    ])
    await wrapper.get('[data-test="import-verifier"]').trigger('click')
    await flushPromises()
    await wrapper.get('[data-test="import-importer"]').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-test="import-enregistre"]').text()).toBe('Import enregistré.')
    const history = wrapper.get('[data-test="import-historique"]').text()
    expect(history).toContain('29/11/2026')
    expect(history).toContain('2 agents, 1 coordonnées')
  })
})
