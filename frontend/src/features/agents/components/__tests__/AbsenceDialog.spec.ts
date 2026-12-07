import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/absences'
import * as conges from '@/features/agents/api/conges'
import * as documents from '@/features/agents/api/documents'
import * as referentiels from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import AbsenceDialog from '../AbsenceDialog.vue'

vi.mock('@/features/agents/api/absences', async (original) => ({
  ...(await original<typeof api>()),
  ajouterAbsence: vi.fn<typeof api.ajouterAbsence>(),
  corrigerAbsence: vi.fn<typeof api.corrigerAbsence>(),
}))
vi.mock('@/features/agents/api/conges', async (original) => ({
  ...(await original<typeof conges>()),
  fetchApercuConge: vi.fn<typeof conges.fetchApercuConge>(),
}))
vi.mock('@/features/agents/api/documents')
vi.mock('@/features/agents/api/evenements')
vi.mock('@/features/referentiels/api/referentiels')

const PERIODE = { date_ouverture: '2015-01-01', date_fermeture: null }
const TYPE = {
  effet_paie_libelle: 'Rémunérée',
  type_document: null,
  type_document_libelle: null,
  duree_max: null,
  unite_duree: '' as const,
  compte_conge: false,
  avec_validation: true,
  ...PERIODE,
}
const TYPES: referentiels.TypeAbsence[] = [
  { ...TYPE, id: 1, code: 'CA', nom: 'Congé annuel', effet_paie: 'remuneree', compte_conge: true },
  {
    ...TYPE,
    id: 3,
    code: 'MAL',
    nom: 'Maladie',
    effet_paie: 'retenue_salaire',
    effet_paie_libelle: 'Retenue sur salaire',
    type_document: 5,
    type_document_libelle: 'CMD — Certificat médical',
    duree_max: 6,
    unite_duree: 'mois',
  },
  { ...TYPE, id: 9, code: 'OLD', nom: 'Ancien', effet_paie: 'remuneree',
    date_fermeture: '2020-01-01' }, // prettier-ignore
]
const CERTIFICAT = {
  id: 40,
  type_document: 5,
  type_document_code: 'CMD',
  type_document_nom: 'Certificat médical',
  nom_original: 'certificat.pdf',
  date_document: '2025-03-10',
  retire: false,
} as documents.Document

async function open() {
  const wrapper = mount(AbsenceDialog, {
    props: { agentId: 7, visible: false, absence: null },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await wrapper.setProps({ visible: true })
  await flushPromises()
  return wrapper
}

const el = (test: string) => document.querySelector(`[data-test="${test}"]`) as HTMLElement

describe('AbsenceDialog', () => {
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
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) // prettier-ignore
    vi.mocked(referentiels.fetchTypesAbsence).mockResolvedValue(TYPES)
    vi.mocked(documents.listDocuments).mockResolvedValue([CERTIFICAT])
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('offers the open types and asks for the piece of a type that needs one', async () => {
    const wrapper = await open()
    expect(document.body.textContent).toContain('Ajouter une absence')
    const select = wrapper.findComponent({ name: 'Select' })
    expect((select.props('options') as { nom: string }[]).map((t) => t.nom)).toEqual([
      'Congé annuel',
      'Maladie',
    ])
    expect(el('ab-piece')).toBeNull()
    await select.vm.$emit('update:modelValue', 3)
    await flushPromises()
    expect(el('ab-piece').textContent).toContain('CMD — Certificat médical')
    expect(el('ab-regle').textContent).toContain('Retenue sur salaire · 6 mois au plus')
  })

  it('shows the working days and the balance after a leave, and warns beyond it', async () => {
    vi.mocked(conges.fetchApercuConge).mockResolvedValue({
      jours: 5, solde: 2, solde_apres: -3, au_dela: 3,
    }) // prettier-ignore
    const wrapper = await open()
    const pickers = wrapper.findAllComponents({ name: 'DatePicker' })
    await pickers[0]!.vm.$emit('update:modelValue', new Date(2026, 2, 9))
    await pickers[1]!.vm.$emit('update:modelValue', new Date(2026, 2, 13))
    await flushPromises()
    expect(conges.fetchApercuConge).not.toHaveBeenCalled()
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 1)
    await flushPromises()
    expect(conges.fetchApercuConge).toHaveBeenCalledWith(7, '2026-03-09', '2026-03-13', undefined)
    expect(el('ab-solde').textContent).toContain('5 jours ouvrés')
    expect(el('ab-solde').textContent).toContain('solde après : -3 jours')
    expect(el('ab-au-dela').textContent).toContain('approbation de la Direction RH requise')
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 3)
    await flushPromises()
    expect(el('ab-solde')).toBeNull()
  })

  it('sends the chosen piece with the entry and shows errors on their fields', async () => {
    vi.mocked(api.ajouterAbsence).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        date_debut: ["L'agent est déjà absent sur une partie de ces jours."],
      }),
    )
    const wrapper = await open()
    const select = wrapper.findComponent({ name: 'Select' })
    await select.vm.$emit('update:modelValue', 3)
    await flushPromises()
    const pickers = wrapper.findAllComponents({ name: 'DatePicker' })
    await pickers[0]!.vm.$emit('update:modelValue', new Date(2025, 2, 10))
    await pickers[1]!.vm.$emit('update:modelValue', new Date(2025, 2, 14))
    const piece = wrapper.findAllComponents({ name: 'Select' })[1]!
    await piece.vm.$emit('update:modelValue', 40)
    await flushPromises()
    expect(el('ab-duree').textContent).toBe('5 jours')
    el('absence-enregistrer').click()
    await flushPromises()
    expect(api.ajouterAbsence).toHaveBeenCalledWith(7, {
      type: 3,
      date_debut: '2025-03-10',
      date_fin: '2025-03-14',
      motif: '',
      documents: [40],
    })
    expect(document.body.textContent).toContain('déjà absent')
    expect(wrapper.emitted('enregistre')).toBeUndefined()
  })

  it('shows a refused upload under the piece and records nothing', async () => {
    vi.mocked(documents.uploadDocument).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        type_document: ['Vous ne pouvez pas déposer de pièce de ce type.'],
      }),
    )
    const wrapper = await open()
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 3)
    await flushPromises()
    const pickers = wrapper.findAllComponents({ name: 'DatePicker' })
    await pickers[0]!.vm.$emit('update:modelValue', new Date(2025, 2, 10))
    await pickers[1]!.vm.$emit('update:modelValue', new Date(2025, 2, 14))
    const input = el('ab-fichier') as HTMLInputElement
    Object.defineProperty(input, 'files', { value: [new File(['%PDF'], 'certificat.pdf')] })
    input.dispatchEvent(new Event('change'))
    await flushPromises()
    el('absence-enregistrer').click()
    await flushPromises()
    expect(el('ab-piece').textContent).toContain('Vous ne pouvez pas déposer de pièce de ce type.')
    expect(api.ajouterAbsence).not.toHaveBeenCalled()
    expect(wrapper.emitted('enregistre')).toBeUndefined()
  })
})
