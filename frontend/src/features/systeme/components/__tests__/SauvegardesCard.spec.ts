import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'

import * as api from '@/features/systeme/api/sauvegarde'

import SauvegardesCard from '../SauvegardesCard.vue'

vi.mock('@/features/systeme/api/sauvegarde')

async function monter(etat: api.EtatSauvegardes) {
  vi.mocked(api.fetchSauvegardes).mockResolvedValue(etat)
  const wrapper = mount(SauvegardesCard, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('SauvegardesCard', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows the last backup and the last test', async () => {
    const wrapper = await monter({
      sauvegarde: {
        debut: '2026-12-28T01:30:00+01:00',
        fichier: 'x',
        taille: 5_242_880,
        copie: { ok: true, erreur: '' },
      },
      essai: { debut: '2026-10-05T03:00:00+01:00', ok: true, secondes: 42 },
      problemes: [],
    })
    expect(wrapper.text()).toContain('28 décembre 2026')
    expect(wrapper.text()).toContain('5 Mo')
    expect(wrapper.text()).toContain('réussi en 42 s')
    expect(wrapper.find('[data-test=sauvegarde-probleme]').exists()).toBe(false)
  })

  it('says what is missing', async () => {
    const wrapper = await monter({
      sauvegarde: null,
      essai: null,
      problemes: ["Aucune sauvegarde n'a encore réussi."],
    })
    expect(wrapper.get('[data-test=sauvegarde-probleme]').text()).toContain('Aucune sauvegarde')
  })
})
