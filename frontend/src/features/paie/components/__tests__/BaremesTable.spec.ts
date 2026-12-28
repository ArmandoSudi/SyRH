import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToastService from 'primevue/toastservice'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as baremesApi from '@/features/paie/api/baremes'
import type { Bareme } from '@/features/paie/api/baremes'
import * as rubriquesApi from '@/features/paie/api/rubriques'
import type { RubriquePaie } from '@/features/paie/api/rubriques'
import * as referentielsApi from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

import BaremesTable from '../BaremesTable.vue'

vi.mock('@/features/paie/api/rubriques', async (original) => ({
  ...(await original<typeof rubriquesApi>()),
  fetchRubriques: vi.fn<typeof rubriquesApi.fetchRubriques>(),
}))
vi.mock('@/features/paie/api/baremes', async (original) => ({
  ...(await original<typeof baremesApi>()),
  fetchBaremes: vi.fn<typeof baremesApi.fetchBaremes>(),
  creerBareme: vi.fn<typeof baremesApi.creerBareme>(),
  corrigerBareme: vi.fn<typeof baremesApi.corrigerBareme>(),
}))
vi.mock('@/features/referentiels/api/referentiels')

const PERIODE = { date_ouverture: '2015-01-01', date_fermeture: null }
const VIDE = {
  taux: null,
  montant_enfant: null,
  montant_epouse: null,
  montants: [],
  tranches: [],
  correction_refusee: '',
}

const SAL_2015: Bareme = {
  ...VIDE,
  id: 21,
  rubrique: 1,
  rubrique_code: 'SAL-BASE',
  date_effet: '2015-01-01',
  montants: [
    { grade: 1, grade_code: 'CS', grade_nom: 'Chef de service', montant: '1000.00' },
    { grade: 2, grade_code: 'DIR', grade_nom: 'Directeur', montant: '1500.00' },
  ],
}
const SYN_2015: Bareme = {
  ...VIDE,
  id: 22,
  rubrique: 10,
  rubrique_code: 'SYN',
  date_effet: '2015-01-01',
  taux: '2.00',
}
const IPR_2015: Bareme = {
  ...VIDE,
  id: 23,
  rubrique: 11,
  rubrique_code: 'IPR',
  date_effet: '2015-01-01',
  tranches: [
    { plafond: '400.00', taux: '10.00' },
    { plafond: null, taux: '12.00' },
  ],
}

function item(
  id: number,
  code: string,
  libelle: string,
  genre: RubriquePaie['genre_bareme'],
  enVigueur: Bareme | null,
): RubriquePaie {
  return {
    id,
    code,
    libelle,
    libelle_en: libelle,
    nature: 'gain',
    mode_calcul: genre === 'taux' ? 'taux_base' : 'calcule',
    role: '',
    organisme: '',
    base: '',
    imposable: false,
    cotisable: false,
    ordre: 10,
    ...PERIODE,
    genre_bareme: genre,
    bareme_en_vigueur: enVigueur,
  }
}

const RUBRIQUES: RubriquePaie[] = [
  item(1, 'SAL-BASE', 'Salaire de base', 'par_grade', SAL_2015),
  item(10, 'SYN', 'Cotisation syndicale', 'taux', SYN_2015),
  item(11, 'IPR', 'IPR', 'tranches_ipr', IPR_2015),
  item(12, 'CNSS-P', 'CNSS, part patronale', 'taux', null),
  item(13, 'AVA', 'Avance sur salaire', '', null),
]

const GRADES = [
  { id: 1, code: 'CS', nom: 'Chef de service', categorie: 1, rang: 1, ...PERIODE },
  { id: 2, code: 'DIR', nom: 'Directeur', categorie: 1, rang: 2, ...PERIODE },
  { id: 3, code: 'AT', nom: 'Attaché', categorie: 1, rang: 0, ...PERIODE },
]

function signIn(...permissions: string[]) {
  useAuthStore().user = {
    id: 1,
    username: 'remuneration',
    first_name: '',
    last_name: '',
    email: '',
    groups: ['Rémunération'],
    permissions: ['accounts.access_paie', ...permissions],
    agent: null,
    recoit_alertes: false,
    resume_quotidien: true,
    inactivite: 30,
  }
}

/** French numbers use narrow no-break spaces between thousands. */
const espaces = (texte: string) => texte.replace(/[\u202f\u00a0]/g, ' ')

const EDITEUR = ['paie.view_bareme', 'paie.add_bareme', 'paie.change_bareme']

async function mountTable() {
  const wrapper = mount(BaremesTable, {
    global: { plugins: [PrimeVue, ToastService], stubs: { teleport: true } },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

async function voir(wrapper: Awaited<ReturnType<typeof mountTable>>, code: string) {
  const row = wrapper
    .findAll('[data-test="baremes"] tbody tr')
    .find((tr) => tr.text().includes(code))!
  await row.get('[data-test="bareme-voir"]').trigger('click')
  await flushPromises()
}

describe('Paie › Barèmes', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
    vi.mocked(rubriquesApi.fetchRubriques).mockResolvedValue(RUBRIQUES)
    vi.mocked(referentielsApi.fetchGrades).mockResolvedValue(GRADES)
    vi.mocked(baremesApi.fetchBaremes).mockImplementation(async (id) =>
      [SAL_2015, SYN_2015, IPR_2015].filter((b) => b.rubrique === id),
    )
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

  it('lists the items that take a scale, with their version in force or « À renseigner »', async () => {
    signIn()
    const wrapper = await mountTable()

    const rows = wrapper.findAll('[data-test="baremes"] tbody tr').map((tr) => tr.text())
    expect(rows).toHaveLength(4)
    expect(rows.some((r) => r.includes('AVA'))).toBe(false)
    const resumes = wrapper.findAll('[data-test="resume"]').map((r) => espaces(r.text()))
    expect(resumes).toEqual(['2 grades, de 1 000 USD à 1 500 USD', '2 %', '2 tranches'])
    expect(rows[3]).toContain('À renseigner')
  })

  it("shows an item's versions and the values of the one in force", async () => {
    signIn()
    const wrapper = await mountTable()
    await voir(wrapper, 'IPR')

    expect(baremesApi.fetchBaremes).toHaveBeenCalledWith(11)
    const valeurs = wrapper.get('[data-test="bareme-valeurs"]').text()
    expect(valeurs).toContain('Jusqu’à 400 USD')
    expect(valeurs).toContain('Au-delà de 400 USD')
    expect(valeurs).toContain('12 %')
  })

  it('offers « Nouvelle version » and « Corriger » only with the edit rights', async () => {
    signIn()
    let wrapper = await mountTable()
    await voir(wrapper, 'SYN')
    expect(wrapper.find('[data-test="bareme-nouvelle"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="version-corriger"]').exists()).toBe(false)
    wrapper.unmount()

    signIn(...EDITEUR)
    wrapper = await mountTable()
    await voir(wrapper, 'SYN')
    expect(wrapper.find('[data-test="bareme-nouvelle"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="version-corriger"]').exists()).toBe(true)
  })

  it('explains why a version already paid is not corrected', async () => {
    signIn(...EDITEUR)
    const refus = 'La paie de novembre 2026 est enregistrée.'
    vi.mocked(baremesApi.fetchBaremes).mockResolvedValue([
      { ...SYN_2015, id: 30, date_effet: '2026-12-01' },
      { ...SYN_2015, correction_refusee: refus },
    ])
    const wrapper = await mountTable()
    await voir(wrapper, 'SYN')
    expect(wrapper.findAll('[data-test="version-corriger"]')).toHaveLength(1)
    expect(wrapper.get('[data-test="version-verrouillee"]').attributes('title')).toBe(refus)
    expect(wrapper.find('[data-test="bareme-nouvelle"]').exists()).toBe(true)
  })

  it('prefills a new amount-per-grade version from the one in force, for the open grades', async () => {
    signIn(...EDITEUR)
    vi.mocked(baremesApi.creerBareme).mockResolvedValue({ ...SAL_2015, id: 30 })
    const wrapper = await mountTable()
    await voir(wrapper, 'SAL-BASE')
    await wrapper.get('[data-test="bareme-nouvelle"]').trigger('click')
    await flushPromises()

    const grille = wrapper.get('[data-test="bareme-grades"]')
    const valeur = (code: string) =>
      espaces(
        grille.get<HTMLInputElement>(`[data-test="bareme-grade-${code}"] input`).element.value,
      )
    expect(valeur('DIR')).toBe('1 500')
    expect(valeur('AT')).toBe('')

    wrapper
      .get('[data-test="bareme-date_effet"]')
      .findComponent({ name: 'DatePicker' })
      .vm.$emit('update:modelValue', new Date(2027, 0, 1))
    await flushPromises()
    await wrapper.get('[data-test="bareme-dialog"] form').trigger('submit')
    await flushPromises()

    expect(baremesApi.creerBareme).toHaveBeenCalledWith({
      rubrique: 1,
      date_effet: '2027-01-01',
      montants: [
        { grade: 1, montant: 1000 },
        { grade: 2, montant: 1500 },
        { grade: 3, montant: null },
      ],
    })
    expect(referentielsApi.fetchGrades).toHaveBeenLastCalledWith({ date: '2027-01-01' })
  })

  it('shows the refusals under their field', async () => {
    signIn(...EDITEUR)
    vi.mocked(baremesApi.creerBareme).mockRejectedValue(
      new ApiError(400, 'API responded 400', {
        tranches: ['Tranche 2 : le plafond doit dépasser celui de la tranche précédente.'],
        date_effet: ['Indiquez la date d’effet.'],
      }),
    )
    const wrapper = await mountTable()
    await voir(wrapper, 'IPR')
    await wrapper.get('[data-test="bareme-nouvelle"]').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('[data-test="tranche"]')).toHaveLength(2)
    await wrapper.get('[data-test="tranche-ajouter"]').trigger('click')
    expect(wrapper.findAll('[data-test="tranche"]')).toHaveLength(3)
    await wrapper.get('[data-test="bareme-dialog"] form').trigger('submit')
    await flushPromises()

    expect(vi.mocked(baremesApi.creerBareme).mock.calls[0]![0].tranches).toEqual([
      { plafond: 400, taux: 10 },
      { plafond: null, taux: null },
      { plafond: null, taux: 12 },
    ])
    expect(wrapper.get('[data-test="erreur-tranches"]').text()).toContain('Tranche 2')
    expect(wrapper.get('[data-test="erreur-date_effet"]').text()).toContain('Indiquez la date')
    expect(wrapper.find('[data-test="bareme-erreur"]').exists()).toBe(false)
  })

  it('corrects a rate, sending its date and value', async () => {
    signIn(...EDITEUR)
    vi.mocked(baremesApi.corrigerBareme).mockResolvedValue({ ...SYN_2015, taux: '2.50' })
    const wrapper = await mountTable()
    await voir(wrapper, 'SYN')
    await wrapper.get('[data-test="version-corriger"]').trigger('click')
    await flushPromises()

    expect(wrapper.get<HTMLInputElement>('[data-test="bareme-taux"] input').element.value).toBe(
      '2 %',
    )
    await wrapper.get('[data-test="bareme-dialog"] form').trigger('submit')
    await flushPromises()
    expect(baremesApi.corrigerBareme).toHaveBeenCalledWith(22, {
      date_effet: '2015-01-01',
      taux: 2,
    })
  })
})
