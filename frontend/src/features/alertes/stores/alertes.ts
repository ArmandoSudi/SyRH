import { ref } from 'vue'
import { defineStore } from 'pinia'

import {
  fetchCompte,
  fetchRecentes,
  marquerVue,
  toutMarquerVu,
  type Alerte,
} from '@/features/alertes/api/alertes'

/**
 * The user's unseen alerts (notifications D3, D5): the bell's count and panel, shared with
 * the « Alertes » page and the dashboard card so a mark anywhere updates them all.
 */
export const useAlertesStore = defineStore('alertes', () => {
  const nouvelles = ref(0)
  const recentes = ref<Alerte[]>([])
  /** Bumped after each mark, so the page and the card can reload what they show. */
  const version = ref(0)

  async function rafraichir() {
    try {
      nouvelles.value = (await fetchCompte()).nouvelles
    } catch {
      // The badge is a hint: the page itself reports errors.
    }
  }

  async function chargerRecentes() {
    recentes.value = await fetchRecentes()
  }

  async function vue(alerte: Alerte) {
    if (!alerte.nouvelle) return
    await marquerVue(alerte.id)
    for (const row of recentes.value) if (row.id === alerte.id) row.nouvelle = false
    version.value++
    await rafraichir()
  }

  async function toutVu() {
    await toutMarquerVu()
    for (const row of recentes.value) row.nouvelle = false
    nouvelles.value = 0
    version.value++
  }

  return { nouvelles, recentes, version, rafraichir, chargerRecentes, vue, toutVu }
})
