import { computed, onMounted, ref, type Ref } from 'vue'
import { useToast } from 'primevue/usetoast'

import { normalise } from '@/features/referentiels/components/tree'
import { messagesErreur } from '@/features/validations/components/statuts'

/** A whole list of the module, searched here, and the row being typed (training catalogue D5). */
export function useCatalogue<T extends { id: number; actif: boolean }>(
  lire: () => Promise<T[]>,
  ecrire: (id: number, body: { actif: boolean }) => Promise<T>,
  textes: (row: T) => string[],
) {
  const toast = useToast()
  const rows = ref<T[]>([]) as Ref<T[]>
  const loading = ref(true)
  const error = ref<string | null>(null)
  const texte = ref('')

  async function charger() {
    loading.value = true
    error.value = null
    try {
      rows.value = await lire()
    } catch (e) {
      error.value = messagesErreur(e).join(' ')
    } finally {
      loading.value = false
    }
  }
  onMounted(charger)

  const visibles = computed(() => {
    const cherche = normalise(texte.value.trim())
    return rows.value.filter((r) => textes(r).some((t) => normalise(t).includes(cherche)))
  })

  const formulaire = ref(false)
  const choisi = ref<T | null>(null) as Ref<T | null>
  function saisir(row: T | null) {
    choisi.value = row
    formulaire.value = true
  }

  function fait(summary: string) {
    toast.add({ severity: 'success', summary, life: 4000 })
    void charger()
  }

  /** Out of the catalogue, or back in it. */
  async function basculer(row: T) {
    try {
      await ecrire(row.id, { actif: !row.actif })
      fait(row.actif ? 'Retiré du catalogue.' : 'Remis au catalogue.')
    } catch (e) {
      toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
    }
  }

  return { rows, loading, error, texte, visibles, formulaire, choisi, saisir, fait, basculer }
}
