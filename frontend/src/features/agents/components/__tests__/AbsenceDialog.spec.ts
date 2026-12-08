import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/agents/api/absences'
import * as conges from '@/features/agents/api/conges'
import * as maladies from '@/features/agents/api/maladies'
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
vi.mock('@/features/agents/api/maladies')
vi.mock('@/features/agents/api/documents')
vi.mock('@/features/agents/api/evenements')
vi.mock('@/features/referentiels/api/referentiels')

const PERIODE = { date_ouverture: '2015-01-01', date_fermeture: null }
const TYPE = {
  nature: 'ordinaire' as const,
  nature_libelle: 'Ordinaire',
  effet_paie_libelle: 'Rémunérée',
  type_document: null,
  type_document_libelle: null,
  duree_max: null,
  unite_duree: '' as const,
  compte_conge: false,
  avec_validation: true,
  compte_absenteisme: false,
  ...PERIODE,
}
const TYPES: referentiels.TypeAbsence[] = [
  { ...TYPE, id: 1, code: 'CA', nom: 'Congé annuel', effet_paie: 'remuneree', compte_conge: true },
  {
    ...TYPE,
    id: 3,
    code: 'MAL',
    nom: 'Maladie',
    nature: 'maladie',
    effet_paie: 'retenue_salaire',
    effet_paie_libelle: 'Retenue sur salaire',
    type_document: 5,
    type_document_libelle: 'CMD — Certificat médical',
    duree_max: 6,
    unite_duree: 'mois',
  },
  {
    ...TYPE,
    id: 4,
    code: 'MAT',
    nom: 'Maternité',
    nature: 'maternite',
    effet_paie: 'transport_retenu',
    effet_paie_libelle: 'Transport non versé',
    duree_max: 3,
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

async function open(feminin = false) {
  const wrapper = mount(AbsenceDialog, {
    props: { agentId: 7, feminin, visible: false, absence: null },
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

  it('shows the cumul of a sick leave and warns past the limit', async () => {
    vi.mocked(maladies.fetchApercuMaladie).mockResolvedValue({
      jours: 5, cumul: 186, limite: 184, limite_libelle: 'six mois', au_dela: 2,
    }) // prettier-ignore
    const wrapper = await open()
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 3)
    const pickers = wrapper.findAllComponents({ name: 'DatePicker' })
    await pickers[0]!.vm.$emit('update:modelValue', new Date(2026, 2, 9))
    await pickers[1]!.vm.$emit('update:modelValue', new Date(2026, 2, 13))
    await flushPromises()
    expect(maladies.fetchApercuMaladie).toHaveBeenLastCalledWith(
      7,
      3,
      '2026-03-09',
      '2026-03-13',
      undefined,
    )
    expect(el('ab-maladie').textContent).toContain('186 jours sur 184')
    expect(el('ab-maladie-au-dela').textContent).toContain('Au-delà de six mois de maladie')
  })

  it('sets the last day of a maternity leave and sends its birth dates', async () => {
    vi.mocked(maladies.fetchFinMaternite).mockResolvedValue('2026-06-08')
    vi.mocked(api.ajouterAbsence).mockResolvedValue({} as api.AbsenceFiche)
    const wrapper = await open(true)
    await wrapper.findComponent({ name: 'Select' }).vm.$emit('update:modelValue', 4)
    await flushPromises()
    const pickers = wrapper.findAllComponents({ name: 'DatePicker' })
    expect(pickers).toHaveLength(4)
    expect(pickers[1]!.props('disabled')).toBe(true)
    await pickers[0]!.vm.$emit('update:modelValue', new Date(2026, 2, 9))
    await pickers[2]!.vm.$emit('update:modelValue', new Date(2026, 3, 1))
    await flushPromises()
    expect(maladies.fetchFinMaternite).toHaveBeenLastCalledWith(7, 4, '2026-03-09')
    expect(el('ab-regle').textContent).toBe('Transport non versé · 3 mois')
    el('absence-enregistrer').click()
    await flushPromises()
    expect(api.ajouterAbsence).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        type: 4,
        date_debut: '2026-03-09',
        date_fin: '2026-06-08',
        naissance_prevue: '2026-04-01',
        naissance: null,
      }),
    )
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
      naissance_prevue: null,
      naissance: null,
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
