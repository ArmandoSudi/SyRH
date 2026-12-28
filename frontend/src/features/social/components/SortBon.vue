<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import {
  annulerBon,
  retirerUtilisation,
  utiliserBon,
  type BonDetail,
} from '@/features/social/api/bons'
import { useAuthStore } from '@/features/auth/stores/auth'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'

import { useEnvoi } from '@/shared/forms/useEnvoi'

/**
 * What Social does with an issued voucher (voucher lifecycle D4 to D7): mark it used, withdraw the
 * mark, cancel it. One small form at a time, on the card.
 */
const props = defineProps<{ bon: BonDetail }>()
const emit = defineEmits<{ change: [texte: string] }>()

const auth = useAuthStore()
const { errors, general, sending, effacer, envoyer } = useEnvoi()
const geste = ref<'utiliser' | 'retirer' | 'annuler' | null>(null)
const jour = ref<Date | null>(null)
const motif = ref('')
const pied = ref<HTMLElement | null>(null)
watch(
  () => [props.bon.id, props.bon.statut],
  () => ouvrir(null),
)
function ouvrir(choisi: typeof geste.value) {
  effacer()
  geste.value = choisi
  jour.value = null
  motif.value = ''
  // The card may be longer than the screen.
  if (choisi) void nextTick(() => pied.value?.scrollIntoView?.({ block: 'end' }))
}

const peutUtiliser = computed(
  () =>
    auth.can('social.add_utilisationbon') &&
    !props.bon.urgence &&
    ['emis', 'expire'].includes(props.bon.statut),
)
const peutRetirer = computed(
  () => auth.can('social.change_utilisationbon') && props.bon.utilisation !== null,
)
const debut = computed(() => parseDate(props.bon.date_emission)!)
const fin = computed(() => {
  const dernier = parseDate(props.bon.date_fin)!
  return dernier < new Date() ? dernier : new Date()
})

async function confirmer() {
  const { id, numero } = props.bon
  const gestes = {
    utiliser: [
      () => utiliserBon(id, jour.value && localDate(jour.value)),
      `Bon ${numero} marqué utilisé.`,
    ],
    retirer: [() => retirerUtilisation(id), `L'utilisation du bon ${numero} est retirée.`],
    annuler: [() => annulerBon(id, motif.value.trim()), `Bon ${numero} annulé.`],
  } as const
  const [faire, texte] = gestes[geste.value!]
  if (await envoyer(faire)) emit('change', texte)
}
</script>

<template>
  <div
    v-if="peutUtiliser || peutRetirer || bon.peut_annuler"
    ref="pied"
    class="sort"
    data-test="bon-sort"
  >
    <div v-if="!geste" class="choix">
      <Button
        v-if="peutUtiliser"
        label="Marquer utilisé"
        icon="pi pi-check-circle"
        severity="secondary"
        outlined
        data-test="bon-utiliser"
        @click="ouvrir('utiliser')"
      />
      <Button
        v-if="peutRetirer"
        label="Retirer l'utilisation"
        icon="pi pi-undo"
        severity="secondary"
        outlined
        data-test="bon-retirer"
        @click="ouvrir('retirer')"
      />
      <Button
        v-if="bon.peut_annuler"
        label="Annuler le bon"
        icon="pi pi-ban"
        severity="danger"
        text
        data-test="bon-annuler"
        @click="ouvrir('annuler')"
      />
    </div>
    <form v-else class="form" novalidate data-test="bon-geste" @submit.prevent="confirmer">
      <Message v-if="general" severity="error" :closable="false" data-test="bon-geste-refus">
        {{ general }}
      </Message>
      <div v-if="geste === 'utiliser'" class="champ">
        <label for="bon-jour">Jour des soins</label>
        <DatePicker
          v-model="jour"
          input-id="bon-jour"
          date-format="dd/mm/yy"
          :min-date="debut"
          :max-date="fin"
          show-icon
          icon-display="input"
          :invalid="Boolean(errors.date_soins)"
          data-test="bon-jour"
        />
        <small class="sy-muted">
          Entre le {{ formatDate(bon.date_emission) }} et le {{ formatDate(localDate(fin)) }}.
        </small>
        <small v-if="errors.date_soins" class="erreur">{{ errors.date_soins.join(' ') }}</small>
      </div>
      <p v-else-if="geste === 'retirer'">
        Le bon ne sera plus « Utilisé ». À faire seulement s'il a été marqué par erreur, ou avec un
        mauvais jour.
      </p>
      <div v-else class="champ">
        <p>
          L'annulation est définitive : le bon ne s'imprimera plus. Si le papier circule encore, la
          vérification de son code dira qu'il est annulé.
        </p>
        <label for="bon-motif">Motif</label>
        <InputText
          id="bon-motif"
          v-model="motif"
          maxlength="255"
          :invalid="Boolean(errors.motif)"
          data-test="bon-motif"
        />
        <small v-if="errors.motif" class="erreur">{{ errors.motif.join(' ') }}</small>
      </div>
      <div class="actions">
        <Button label="Revenir" severity="secondary" text type="button" @click="ouvrir(null)" />
        <Button
          :label="
            { utiliser: 'Marquer utilisé', retirer: 'Retirer', annuler: 'Annuler le bon' }[geste]
          "
          :severity="geste === 'annuler' ? 'danger' : undefined"
          type="submit"
          :loading="sending"
          data-test="bon-confirmer"
        />
      </div>
    </form>
  </div>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.sort {
  width: 100%;
}

.choix {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
}
</style>
