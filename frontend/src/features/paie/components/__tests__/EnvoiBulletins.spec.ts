import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'

import { useAuthStore } from '@/features/auth/stores/auth'
import * as api from '@/features/paie/api/envois'
import type { Envois, EnvoisPossibles, LigneEnvoi } from '@/features/paie/api/envois'
import { ApiError } from '@/shared/utils/http'

import EnvoiBulletins from '../EnvoiBulletins.vue'

vi.mock('@/features/paie/api/envois')

const ligne = (bulletin: number, nom: string, extra: Partial<LigneEnvoi> = {}): LigneEnvoi => ({
  bulletin,
  matricule: `M${bulletin}`,
  nom,
  unite: 'Service paie',
  issue: null,
  issue_libelle: 'À envoyer',
  le: null,
  erreur: '',
  tentatives: 0,
  ...extra,
})

const JAMAIS: EnvoisPossibles = {
  envoyable: true,
  blocage: '',
  en_cours: false,
  lot: null,
  totaux: { a_envoyer: 3, envoye: 0, sans_adresse: 0, decede: 0, echec: 0 },
  previsions: { partiront: 2, sans_adresse: 1, decedes: 0 },
  agents: [ligne(1, 'Banza Élise'), ligne(2, 'Dikembe Paul'), ligne(3, 'Eale Jeanne')],
}
const LOT = {
  statut: 'termine' as const,
  statut_libelle: 'Terminé',
  lance_par: 'Kabeya Olivier',
  lance_le: '2026-12-22T09:00:00Z',
  debut: '2026-12-22T09:00:01Z',
  fin: '2026-12-22T09:01:00Z',
  envoyes: 1,
  sans_adresse: 1,
  decedes: 0,
  echecs: 1,
  erreur: '',
}
const APRES: EnvoisPossibles = {
  ...JAMAIS,
  lot: LOT,
  totaux: { a_envoyer: 0, envoye: 1, sans_adresse: 1, decede: 0, echec: 1 },
  previsions: { partiront: 1, sans_adresse: 1, decedes: 0 },
  agents: [
    ligne(1, 'Banza Élise', { issue: 'envoye', issue_libelle: 'Envoyé', le: LOT.fin }),
    ligne(2, 'Dikembe Paul', {
      issue: 'echec',
      issue_libelle: 'Échec',
      le: LOT.fin,
      erreur: 'Le serveur refuse l’adresse du destinataire.',
    }),
    ligne(3, 'Eale Jeanne', { issue: 'sans_adresse', issue_libelle: 'Sans adresse' }),
  ],
}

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

async function monter(envois: Envois, ...permissions: string[]) {
  signIn(...permissions)
  vi.mocked(api.fetchEnvois).mockResolvedValue(envois)
  const wrapper = mount(EnvoiBulletins, {
    props: { periode: 7, mois: '2026-11' },
    global: { plugins: [PrimeVue] },
    attachTo: document.body,
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  setActivePinia(createPinia())
  // The paginator of the table reads the screen's width.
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
  vi.resetAllMocks()
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('EnvoiBulletins', () => {
  it('explains a month never sent and offers to send it', async () => {
    const wrapper = await monter(JAMAIS, 'paie.envoyer_bulletins')
    expect(api.fetchEnvois).toHaveBeenCalledWith(7)
    expect(wrapper.get('[data-test="envois-jamais"]').text()).toContain('novembre 2026')
    expect(wrapper.get('[data-test="envois-envoyer"]').text()).toContain('Envoyer les bulletins')
    expect(wrapper.get('[data-test="envois-total-a_envoyer"]').text()).toContain('3')
  })

  it('confirms with how many will leave, never an address, then sends', async () => {
    vi.mocked(api.envoyerBulletins).mockResolvedValue(APRES)
    const wrapper = await monter(JAMAIS, 'paie.envoyer_bulletins')
    await wrapper.get('[data-test="envois-envoyer"]').trigger('click')
    await flushPromises()
    const dialogue = document.body.querySelector('[data-test="envois-dialog"]')!
    expect(dialogue.querySelector('[data-test="envois-partiront"]')!.textContent).toBe('2')
    expect(dialogue.textContent).toContain('1 agent n’a pas d’adresse')
    expect(dialogue.textContent).not.toContain('@')

    vi.mocked(api.fetchEnvois).mockResolvedValue(APRES)
    ;(dialogue.querySelector('[data-test="envois-confirmer"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(api.envoyerBulletins).toHaveBeenCalledWith(7)
    expect(wrapper.get('[data-test="envois-dernier"]').text()).toContain('Kabeya Olivier')
    expect(wrapper.get('[data-test="envois-envoyer"]').text()).toContain('Renvoyer ce qui reste')
  })

  it('shows each agent’s outcome and the server’s answer', async () => {
    const wrapper = await monter(APRES)
    expect(wrapper.find('[data-test="envois-envoyer"]').exists()).toBe(false)
    await wrapper.get('[data-test="envois-detail"]').trigger('click')
    const issues = wrapper.findAll('[data-test="envois-issue"]').map((t) => t.text())
    expect(issues).toEqual(['Envoyé', 'Échec', 'Sans adresse'])
    expect(wrapper.get('[data-test="envois-raison"]').text()).toContain('destinataire')

    await wrapper.get('input[data-test="envois-recherche"]').setValue('dikembe')
    expect(wrapper.findAll('[data-test="envois-issue"]').map((t) => t.text())).toEqual(['Échec'])
  })

  it('follows a sending in progress until it is done', async () => {
    vi.useFakeTimers()
    const enCours: EnvoisPossibles = {
      ...JAMAIS,
      en_cours: true,
      lot: { ...LOT, statut: 'en_cours' },
    }
    const wrapper = await monter(enCours, 'paie.envoyer_bulletins')
    expect(wrapper.find('[data-test="envois-en-cours"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="envois-envoyer"]').exists()).toBe(false)

    vi.mocked(api.fetchEnvois).mockResolvedValue(APRES)
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()
    expect(api.fetchEnvois).toHaveBeenCalledTimes(2)
    expect(wrapper.find('[data-test="envois-en-cours"]').exists()).toBe(false)
  })

  it('says why a month cannot be sent', async () => {
    const wrapper = await monter({
      envoyable: false,
      blocage: 'Les bulletins partent par courriel une fois la clôture du mois approuvée.',
    })
    expect(wrapper.get('[data-test="envois-blocage"]').text()).toContain('approuvée')
  })

  it('shows a refusal in the dialog', async () => {
    vi.mocked(api.envoyerBulletins).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        mois: ['Les bulletins de ce mois sont déjà en cours d’envoi.'],
      }),
    )
    const wrapper = await monter(JAMAIS, 'paie.envoyer_bulletins')
    await wrapper.get('[data-test="envois-envoyer"]').trigger('click')
    await flushPromises()
    ;(document.body.querySelector('[data-test="envois-confirmer"]') as HTMLButtonElement).click()
    await flushPromises()
    expect(document.body.querySelector('[data-test="envois-refus"]')!.textContent).toContain(
      'déjà en cours',
    )
  })
})
