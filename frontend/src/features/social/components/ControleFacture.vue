<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { montant } from '@/features/paie/api/calcul'
import {
  fetchControle,
  fetchEcartsFacture,
  type Controle,
  type Facture,
  type Ligne,
} from '@/features/social/api/factures'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// The lines that agree neither with their voucher nor with the price list (invoice control D10).
/** `version` changes each time the invoice is read again: its control is too. */
const props = defineProps<{ facture: Facture; version: number; peutEcrire: boolean }>()
defineEmits<{ corriger: [ligne: Ligne]; decider: [ligne: Ligne] }>()

const TAILLE = 50
const controle = ref<Controle | null>(null)
const anomalie = ref<string | null>(null)
const page = ref(1)
const loading = ref(true)
const error = ref<string | null>(null)
const { general, sending, envoyer } = useEnvoi()

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const lu = await fetchControle(props.facture.id, {
      anomalie: anomalie.value,
      page: page.value,
    })
    if (call !== latest) return
    controle.value = lu
    // The last line with this anomaly was corrected: back to all of them.
    if (anomalie.value && !lu.anomalies.some((a) => a.code === anomalie.value)) {
      anomalie.value = null
    }
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
watch(
  () => [props.facture.id, props.version, anomalie.value],
  () => {
    page.value = 1
    void charger()
  },
  { immediate: true },
)
function tourner(choisie: number) {
  page.value = choisie
  void charger()
}

const choix = computed(() =>
  (controle.value?.anomalies ?? []).map((a) => ({
    value: a.code,
    label: `${a.libelle} (${a.nombre})`,
  })),
)
const totaux = computed(() => {
  const t = controle.value?.totaux
  if (!t) return []
  return [
    ['Total écrit', props.facture.total_annonce],
    ['Montant contesté', t.conteste],
    ['Montant à payer', t.a_payer],
  ] as const
})
const ecart = computed(() => Number(controle.value?.totaux.ecart_total ?? 0))
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="controle-erreur">
    Le contrôle n'a pas pu être lu : {{ error }}
  </Message>
  <template v-else-if="controle">
    <dl data-test="controle-totaux">
      <div v-for="[libelle, valeur] in totaux" :key="libelle">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd class="grand">{{ montant(valeur) }} {{ facture.devise }}</dd>
      </div>
    </dl>
    <Message v-if="ecart" severity="warn" :closable="false" data-test="controle-ecart">
      Le total écrit {{ ecart > 0 ? 'dépasse' : 'est inférieur à' }} la somme des lignes de
      {{ montant(Math.abs(ecart).toFixed(2)) }} {{ facture.devise }} :
      {{
        ecart > 0 ? 'cet excédent est contesté aussi' : "l'ARPTC ne paie jamais plus que ce total"
      }}.
    </Message>
    <Message
      v-if="controle.totaux.lignes && !controle.totaux.en_anomalie"
      severity="success"
      :closable="false"
      data-test="controle-accord"
    >
      Toutes les lignes s'accordent avec les bons et la grille tarifaire.
    </Message>

    <template v-if="controle.anomalies.length">
      <div class="toolbar">
        <Select
          v-model="anomalie"
          :options="choix"
          option-label="label"
          option-value="value"
          placeholder="Toutes les anomalies"
          aria-label="Anomalie"
          show-clear
          class="filtre"
          data-test="controle-anomalie"
        />
        <Button
          label="État des écarts"
          icon="pi pi-file-excel"
          severity="secondary"
          outlined
          class="ajouter"
          :loading="sending"
          data-test="controle-excel"
          @click="envoyer(async () => telecharger(await fetchEcartsFacture(facture.id)))"
        />
      </div>
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <p class="sy-muted compte" data-test="controle-compte">
        {{ controle.totaux.en_anomalie }} ligne{{ controle.totaux.en_anomalie > 1 ? 's' : '' }} en
        anomalie sur {{ controle.totaux.lignes }}
      </p>
      <DataTable
        :value="controle.results"
        :loading="loading"
        data-key="id"
        lazy
        size="small"
        :paginator="controle.count > TAILLE"
        :rows="TAILLE"
        :total-records="controle.count"
        :first="(page - 1) * TAILLE"
        class="liste"
        data-test="controle"
        @page="tourner($event.page + 1)"
      >
        <Column header="Ligne facturée" class="facturee">
          <template #body="{ data }">
            <strong>{{ data.patient }}</strong>
            <span class="bloc">{{ [data.code, data.libelle].filter(Boolean).join(' — ') }}</span>
            <span class="bloc sy-muted">
              {{ data.numero_bon || 'Sans numéro de bon' }}, le {{ formatDate(data.date_soins) }}
            </span>
          </template>
        </Column>
        <Column header="Anomalies" class="raisons">
          <template #body="{ data }">
            <ul>
              <li v-for="(a, i) in data.anomalies" :key="i" data-test="controle-raison">
                <strong>{{ a.libelle }}.</strong> {{ a.message }}
              </li>
              <li v-if="data.admis !== null" data-test="controle-decision">
                <strong>Décision du Social.</strong> {{ montant(data.admis) }}
                {{ facture.devise }} admis : « {{ data.motif_admis }} »
              </li>
            </ul>
          </template>
        </Column>
        <Column header="Facturé" class="nombre">
          <template #body="{ data }">{{ montant(data.montant) }}</template>
        </Column>
        <Column header="Contesté" class="nombre">
          <template #body="{ data }">{{ montant(data.conteste) }}</template>
        </Column>
        <Column v-if="peutEcrire" class="fixe">
          <template #header><span class="sr">Actions</span></template>
          <template #body="{ data }">
            <Button
              icon="pi pi-check-square"
              severity="secondary"
              text
              rounded
              :aria-label="`Décider du montant admis pour ${data.patient}`"
              title="Décider du montant admis"
              data-test="controle-decider"
              @click="$emit('decider', data)"
            />
            <Button
              icon="pi pi-pencil"
              severity="secondary"
              text
              rounded
              :aria-label="`Corriger la ligne de ${data.patient}`"
              data-test="controle-corriger"
              @click="$emit('corriger', data)"
            />
          </template>
        </Column>
      </DataTable>
    </template>
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped src="./facture.css"></style>
<style scoped>
.grand {
  font-size: 1.15rem;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.liste :deep(.facturee),
.liste :deep(.raisons) {
  min-width: 14rem;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}
</style>
