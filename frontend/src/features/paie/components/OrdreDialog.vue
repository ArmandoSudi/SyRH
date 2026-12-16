<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import {
  annulerRetour,
  fetchLignesOrdre,
  signalerRetour,
  type LigneOrdre,
  type Ordre,
} from '@/features/paie/api/virements'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, localDate } from '@/shared/utils/dates'

// The rows of an order as sent, and the transfers the bank sent back (bank transfer D14, D17).
const props = defineProps<{ ordre: Ordre | null }>()
const emit = defineEmits<{ close: []; change: [texte: string] }>()
const auth = useAuthStore()

const lignes = ref<LigneOrdre[]>([])
const recherche = ref('')
const loading = ref(false)
const error = ref<string | null>(null)
const choisie = ref<LigneOrdre | null>(null)
const motif = ref('')
const refus = ref<string | null>(null)
const sending = ref(false)

const peutSignaler = computed(() => auth.can('paie.signaler_retour'))

async function load() {
  if (!props.ordre) return
  loading.value = true
  error.value = null
  try {
    lignes.value = (await fetchLignesOrdre(props.ordre.id)).lignes
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}

watch(
  () => props.ordre?.id,
  () => {
    lignes.value = []
    recherche.value = ''
    choisie.value = null
    void load()
  },
  { immediate: true },
)

const visibles = computed(() => {
  const q = recherche.value.trim().toLowerCase()
  return lignes.value.filter((li) =>
    `${li.matricule} ${li.agent_nom} ${li.numero_compte} ${li.banque_code}`
      .toLowerCase()
      .includes(q),
  )
})

function choisir(ligne: LigneOrdre) {
  choisie.value = ligne
  motif.value = ''
  refus.value = null
}

async function faire(appel: () => Promise<void>, texte: string) {
  if (sending.value) return
  sending.value = true
  refus.value = null
  try {
    await appel()
    choisie.value = null
    emit('change', texte)
    await load()
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    sending.value = false
  }
}

const signaler = () =>
  faire(() => signalerRetour(choisie.value!.id, motif.value.trim()), 'Virement retourné')
const annuler = (ligne: LigneOrdre) => faire(() => annulerRetour(ligne.id), 'Retour annulé')
const jour = (iso: string) => formatDate(localDate(new Date(iso)))
</script>

<template>
  <Dialog
    :visible="ordre !== null"
    modal
    :header="ordre ? `Ordre de virement n° ${ordre.numero}` : ''"
    :draggable="false"
    :style="{ width: '58rem' }"
    :breakpoints="{ '1000px': '94vw' }"
    data-test="ordre-dialog"
    @update:visible="emit('close')"
  >
    <template v-if="ordre">
      <p class="sy-muted intro">
        Du {{ formatDate(ordre.jour)
        }}<template v-if="ordre.auteur">, par {{ ordre.auteur }}</template
        >. Les noms, les comptes et les montants sont ceux de ce jour-là.
      </p>
      <Message v-if="error" severity="error" :closable="false">
        Les virements n'ont pas pu être chargés : {{ error }}
      </Message>

      <form v-if="choisie" class="retour" novalidate @submit.prevent="signaler">
        <p>
          La banque a retourné le virement de <strong>{{ choisie.agent_nom }}</strong> :
          <span class="sy-num">{{ montant(choisie.montant) }} USD</span>. L'agent sera à payer à
          nouveau, sur un nouveau compte validé.
        </p>
        <label for="retour-motif">Motif du retour</label>
        <Textarea
          id="retour-motif"
          v-model="motif"
          rows="2"
          maxlength="500"
          auto-resize
          placeholder="Ce que dit l'avis de la banque, et sa date"
          :invalid="Boolean(refus)"
          data-test="retour-motif"
        />
        <small v-if="refus" class="erreur" role="alert" data-test="retour-refus">{{ refus }}</small>
        <div class="actions">
          <Button label="Annuler" severity="secondary" text type="button" @click="choisie = null" />
          <Button
            label="Signaler le retour"
            icon="pi pi-undo"
            type="submit"
            severity="danger"
            :loading="sending"
            data-test="retour-enregistrer"
          />
        </div>
      </form>
      <small v-else-if="refus" class="erreur" role="alert">{{ refus }}</small>

      <InputText
        v-model="recherche"
        placeholder="Agent ou numéro de compte"
        aria-label="Agent ou numéro de compte"
        class="recherche"
        data-test="ordre-recherche"
      />
      <DataTable
        :value="visibles"
        :loading="loading"
        data-key="id"
        paginator
        :rows="15"
        :always-show-paginator="false"
        class="lignes"
        data-test="ordre-lignes"
      >
        <template #empty>
          <p class="sy-muted empty">{{ loading ? 'Chargement…' : 'Aucun virement.' }}</p>
        </template>
        <Column header="Agent">
          <template #body="{ data }">
            <div>{{ data.agent_nom }}</div>
            <div class="sy-muted petit sy-num">{{ data.matricule }}</div>
          </template>
        </Column>
        <Column header="Compte">
          <template #body="{ data }">
            <strong>{{ data.banque_code }}</strong>
            <span class="sy-num numero">{{ data.numero_compte }}</span>
          </template>
        </Column>
        <Column header="Montant (USD)" class="droite">
          <template #body="{ data }">
            <span class="sy-num" :class="{ barre: data.retour }">{{ montant(data.montant) }}</span>
          </template>
        </Column>
        <Column header="Retour">
          <template #body="{ data }">
            <div v-if="data.retour" data-test="ordre-retour">
              <span class="erreur">Retourné</span> : « {{ data.retour.motif }} »
              <div class="sy-muted petit">
                <template v-if="data.retour.par">{{ data.retour.par }}, </template>le
                {{ jour(data.retour.le) }}
              </div>
              <Button
                v-if="peutSignaler && data.retour.annulable"
                label="Annuler le retour"
                size="small"
                severity="secondary"
                outlined
                :disabled="sending"
                :aria-label="`Annuler le retour du virement de ${data.agent_nom}`"
                data-test="retour-annuler"
                @click="annuler(data)"
              />
            </div>
            <Button
              v-else-if="peutSignaler"
              label="Signaler un retour"
              icon="pi pi-undo"
              size="small"
              severity="secondary"
              outlined
              :aria-label="`Signaler le retour du virement de ${data.agent_nom}`"
              data-test="retour-ouvrir"
              @click="choisir(data)"
            />
            <span v-else class="sy-muted">—</span>
          </template>
        </Column>
      </DataTable>
    </template>
  </Dialog>
</template>

<style scoped>
.intro {
  margin: 0 0 var(--sy-space-3);
}

.retour {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin-bottom: var(--sy-space-4);
  padding: var(--sy-space-3);
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
}

.retour p {
  margin: 0;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}

.recherche {
  width: 18rem;
  max-width: 100%;
}

.lignes {
  margin-top: var(--sy-space-3);
}

.lignes :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.lignes :deep(.p-datatable-tbody > tr > td) {
  vertical-align: top;
}

.lignes :deep(.droite) {
  text-align: right;
  white-space: nowrap;
}

.lignes :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.numero {
  margin-left: var(--sy-space-2);
  white-space: nowrap;
}

.barre {
  text-decoration: line-through;
}

.petit {
  font-size: 0.8rem;
}

.erreur {
  color: var(--sy-danger);
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
