import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/systeme/api/messagerie'
import type { Messagerie } from '@/features/systeme/api/messagerie'
import { ApiError } from '@/shared/utils/http'

import MessagerieView from '../MessagerieView.vue'

vi.mock('@/features/systeme/api/messagerie')

const SECURITES: Messagerie['securites'] = [
  { valeur: 'aucune', libelle: 'Aucune' },
  { valeur: 'starttls', libelle: 'STARTTLS' },
  { valeur: 'ssl', libelle: 'SSL' },
]
const VIDE: Messagerie = {
  parametres: null,
  source: 'environnement',
  source_libelle: "Le serveur de l'environnement (EMAIL_URL)",
  securites: SECURITES,
  adresse_essai: 'admin@arptc.example',
}
const ENREGISTRE: Messagerie = {
  ...VIDE,
  source: 'syrh',
  source_libelle: 'Les paramètres de « Messagerie »',
  parametres: {
    hote: 'smtp.arptc.example',
    port: 465,
    securite: 'ssl',
    utilisateur: 'paie@arptc.example',
    expediteur_adresse: 'paie@arptc.example',
    expediteur_nom: 'ARPTC',
    mot_de_passe_defini: true,
    modifie_le: '2026-12-22T09:00:00Z',
    modifie_par: 'Admin Système',
  },
}

function monter() {
  return mount(MessagerieView, { global: { plugins: [PrimeVue] } })
}

afterEach(() => {
  vi.resetAllMocks()
})

describe('MessagerieView', () => {
  it('shows the saved settings, never a password', async () => {
    vi.mocked(api.fetchMessagerie).mockResolvedValue(ENREGISTRE)
    const wrapper = monter()
    await flushPromises()

    expect(wrapper.get('[data-test="messagerie-source"]').text()).toContain('« Messagerie »')
    expect(wrapper.get('[data-test="messagerie-modifie"]').text()).toContain('Admin Système')
    expect((wrapper.get('#messagerie-hote').element as HTMLInputElement).value).toBe(
      'smtp.arptc.example',
    )
    expect((wrapper.get('#messagerie-mot-de-passe').element as HTMLInputElement).value).toBe('')
    expect(wrapper.find('[data-test="messagerie-mot-de-passe-defini"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="messagerie-oublier"]').exists()).toBe(true)
  })

  it('saves what is typed; an empty password keeps the saved one', async () => {
    vi.mocked(api.fetchMessagerie).mockResolvedValue(ENREGISTRE)
    vi.mocked(api.enregistrerMessagerie).mockResolvedValue(ENREGISTRE)
    const wrapper = monter()
    await flushPromises()

    await wrapper.get('#messagerie-nom').setValue('ARPTC — RH')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(api.enregistrerMessagerie).toHaveBeenCalledWith(
      expect.objectContaining({
        hote: 'smtp.arptc.example',
        port: 465,
        securite: 'ssl',
        expediteur_nom: 'ARPTC — RH',
        mot_de_passe: '',
        effacer_mot_de_passe: false,
      }),
    )
    expect(wrapper.find('[data-test="messagerie-enregistre"]').exists()).toBe(true)
  })

  it('clears the password on request', async () => {
    vi.mocked(api.fetchMessagerie).mockResolvedValue(ENREGISTRE)
    vi.mocked(api.enregistrerMessagerie).mockResolvedValue(VIDE)
    const wrapper = monter()
    await flushPromises()

    await wrapper.get('[data-test="messagerie-effacer"]').trigger('click')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(api.enregistrerMessagerie).toHaveBeenCalledWith(
      expect.objectContaining({ mot_de_passe: '', effacer_mot_de_passe: true }),
    )
  })

  it('shows the errors of each field', async () => {
    vi.mocked(api.fetchMessagerie).mockResolvedValue(VIDE)
    vi.mocked(api.enregistrerMessagerie).mockRejectedValue(
      new ApiError(400, 'Requête invalide', {
        hote: ['Saisissez le nom ou l’adresse du serveur.'],
      }),
    )
    const wrapper = monter()
    await flushPromises()

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('Saisissez le nom ou l’adresse du serveur.')
    expect(wrapper.find('[data-test="messagerie-erreur"]').exists()).toBe(false)
  })

  it('sends a test to the address shown and gives the server’s answer', async () => {
    vi.mocked(api.fetchMessagerie).mockResolvedValue(VIDE)
    vi.mocked(api.essayerMessagerie).mockResolvedValue({
      envoye: false,
      message: 'Le serveur refuse le compte ou le mot de passe (535 ).',
    })
    const wrapper = monter()
    await flushPromises()

    expect((wrapper.get('#messagerie-adresse-essai').element as HTMLInputElement).value).toBe(
      'admin@arptc.example',
    )
    await wrapper.get('#messagerie-hote').setValue('smtp.arptc.example')
    await wrapper.get('[data-test="messagerie-essayer"]').trigger('click')
    await flushPromises()

    expect(api.essayerMessagerie).toHaveBeenCalledWith(
      expect.objectContaining({ hote: 'smtp.arptc.example' }),
      'admin@arptc.example',
    )
    expect(wrapper.get('[data-test="messagerie-resultat"]').text()).toContain('refuse le compte')
  })
})
