<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { montant } from '@/features/paie/api/calcul'
import {
  fetchQuotesParts,
  reprendreQuotesParts,
  type QuotesParts,
} from '@/features/paie/api/quotesParts'
import { messagesErreur } from '@/features/validations/components/statuts'
import { ApiError } from '@/shared/utils/http'

/** The agents' share of the care, taken into the month (agent share D10 to D13). */
const props = defineProps<{ mois: string }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const lues = ref<QuotesParts | null>(null)
const rubrique = ref<number | null>(null)
const taux = ref<number | null>(null)
const loading = ref(false)
const sending = ref(false)
const error = ref<string | null>(null)
const errors = ref<Record<string, string[]>>({})
watch(visible, async (ouvert) => {
  if (!ouvert) return
  lues.value = null
  rubrique.value = taux.value = null
  error.value = null
  errors.value = {}
  loading.value = true
  try {
    lues.value = await fetchQuotesParts(props.mois)
    if (lues.value.rubriques.length === 1) rubrique.value = lues.value.rubriques[0]!.id
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
})
const enFrancs = computed(() => lues.value?.agents.some((a) => a.en_service && Number(a.cdf) > 0))

async function reprendre() {
  sending.value = true
  error.value = null
  errors.value = {}
  try {
    const faite = await reprendreQuotesParts({
      mois: props.mois,
      rubrique: rubrique.value,
      taux: enFrancs.value && taux.value !== null ? taux.value.toFixed(2) : null,
    })
    visible.value = false
    const reste = [...faite.absents, ...faite.deja]
    const texte = `${faite.saisies} quote${faite.saisies > 1 ? 's' : ''}-part${faite.saisies > 1 ? 's' : ''} reprise${faite.saisies > 1 ? 's' : ''}.`
    emit('fait', reste.length ? `${texte} Restent pour plus tard : ${reste.join(', ')}.` : texte)
  } catch (e) {
    if (e instanceof ApiError) errors.value = e.fieldErrors
    if (!errors.value.rubrique && !errors.value.taux) error.value = messagesErreur(e).join(' ')
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Quotes-parts des soins"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '760px': '94vw' }"
    data-test="quotes-dialog"
  >
    <Message v-if="error" severity="error" :closable="false" data-test="quotes-erreur">
      {{ error }}
    </Message>
    <p class="sy-muted">
      La part des soins que chaque agent rembourse, pour toute sa famille, sur les factures validées
      qui n'ont pas encore été reprises.
    </p>
    <DataTable
      :value="lues?.agents ?? []"
      :loading="loading"
      data-key="agent"
      size="small"
      paginator
      :rows="10"
      :always-show-paginator="false"
      class="quotes"
      data-test="quotes"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide" data-test="quotes-vide">Rien à reprendre.</p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          {{ data.nom }}
          <span class="petit sy-muted sy-num">{{ data.matricule }}</span>
          <span v-if="!data.en_service" class="petit" data-test="quotes-absent">
            Sans jour de service ce mois-ci : reste pour plus tard.
          </span>
        </template>
      </Column>
      <Column header="USD" class="droite">
        <template #body="{ data }">{{ montant(data.usd) }}</template>
      </Column>
      <Column header="CDF" class="droite">
        <template #body="{ data }">{{ montant(data.cdf) }}</template>
      </Column>
    </DataTable>
    <form v-if="lues?.agents.length" class="form" novalidate @submit.prevent="reprendre">
      <Message v-if="!lues.rubriques.length" severity="warn" :closable="false">
        Créez d'abord, dans « Rubriques », une retenue qui se saisit en montant.
      </Message>
      <template v-else>
        <div class="champ">
          <label for="quotes-rubrique">Retenue</label>
          <Select
            v-model="rubrique"
            label-id="quotes-rubrique"
            :options="lues.rubriques"
            option-label="libelle"
            option-value="id"
            placeholder="Choisir"
            aria-label="Retenue"
            :invalid="Boolean(errors.rubrique)"
            data-test="quotes-rubrique"
          />
          <small v-for="m in errors.rubrique" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div v-if="enFrancs" class="champ">
          <label for="quotes-taux">Taux du jour : 1 USD en CDF</label>
          <InputNumber
            v-model="taux"
            input-id="quotes-taux"
            locale="fr-FR"
            :min="0"
            :max-fraction-digits="2"
            :invalid="Boolean(errors.taux)"
            data-test="quotes-taux"
          />
          <small v-for="m in errors.taux" :key="m" class="erreur">{{ m }}</small>
        </div>
      </template>
      <div class="actions">
        <Button label="Fermer" severity="secondary" text type="button" @click="visible = false" />
        <Button
          v-if="lues.rubriques.length"
          label="Reprendre dans la paie"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="quotes-reprendre"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.form,
.champ {
  display: flex;
  flex-direction: column;
}

.form {
  gap: var(--sy-space-3);
  margin-top: var(--sy-space-4);
}

.champ {
  gap: var(--sy-space-1);
}

.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}

.erreur {
  color: var(--sy-danger);
}

.petit {
  display: block;
  font-size: 0.8rem;
}

.vide {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.quotes :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.quotes :deep(.droite) {
  text-align: right;
  white-space: nowrap;
}

.quotes :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}
</style>
