import { ref } from 'vue'

import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/** Sending one of the forms of « Prêts et avances »: the refusals by field, and the general one. */
export function usePretForm() {
  const errors = ref<FieldErrors>({})
  const general = ref<string | null>(null)
  const sending = ref(false)

  function reset() {
    errors.value = {}
    general.value = null
  }

  async function envoyer(appel: () => Promise<unknown>): Promise<boolean> {
    if (sending.value) return false
    sending.value = true
    reset()
    try {
      await appel()
      return true
    } catch (e) {
      if (e instanceof ApiError) {
        errors.value = e.fieldErrors
        general.value =
          messagesHorsChamps(e).join(' ') || (Object.keys(e.fieldErrors).length ? null : e.message)
      } else {
        general.value = e instanceof Error ? e.message : String(e)
      }
      return false
    } finally {
      sending.value = false
    }
  }

  const erreur = (champ: string) => errors.value[champ] ?? []
  return { erreur, general, sending, reset, envoyer }
}
