import { ref } from 'vue'
import { defineStore } from 'pinia'

import { fetchCompteur } from '@/features/validations/api/validations'

/** The number of operations waiting for the user, shown on the menu (validation D20). */
export const useValidationsStore = defineStore('validations', () => {
  const aValider = ref(0)

  async function rafraichir() {
    try {
      aValider.value = (await fetchCompteur()).a_valider
    } catch {
      // The badge is a hint: the page itself reports errors.
    }
  }

  return { aValider, rafraichir }
})
