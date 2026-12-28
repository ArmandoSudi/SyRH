import { ref } from 'vue'

import type { ErreurFichier } from '@/features/social/api/tarifs'
import { ApiError } from '@/shared/utils/http'

export interface ErreursFichier {
  nombre: number
  erreurs: ErreurFichier[]
}

/** The errors of an imported file come as a list of their own, not as those of a form. */
export function useFichier(envoyer: (appel: () => Promise<unknown>) => Promise<boolean>) {
  const erreurs = ref<ErreursFichier | null>(null)

  /** True once accepted: neither the form nor the file has an error. */
  async function envoyerFichier(appel: () => Promise<unknown>): Promise<boolean> {
    erreurs.value = null
    const fait = await envoyer(async () => {
      try {
        await appel()
      } catch (e) {
        const corps = e instanceof ApiError ? (e.body as Partial<ErreursFichier> | null) : null
        if (!corps?.erreurs) throw e
        erreurs.value = corps as ErreursFichier
      }
    })
    return fait && erreurs.value === null
  }

  return { erreurs, envoyerFichier }
}
