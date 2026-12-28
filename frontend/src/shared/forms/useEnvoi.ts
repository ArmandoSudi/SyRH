import { ref } from 'vue'

import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/** Sends a form once at a time, and sorts the refusal: beside its field, or above the form. */
export function useEnvoi() {
  const errors = ref<FieldErrors>({})
  const general = ref<string | null>(null)
  const sending = ref(false)

  function effacer() {
    errors.value = {}
    general.value = null
  }

  /** True once accepted. */
  async function envoyer(appel: () => Promise<unknown>): Promise<boolean> {
    if (sending.value) return false
    sending.value = true
    effacer()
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

  return { errors, general, sending, effacer, envoyer }
}
