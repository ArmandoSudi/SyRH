<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'

import { montant, signe } from '@/features/paie/api/calcul'
import {
  CAUSES,
  expliquer,
  retirerExplication,
  type CauseDouble,
  type EcartDouble,
} from '@/features/paie/api/double'
import { ApiError, messagesHorsChamps } from '@/shared/utils/http'

// Why the two payrolls differ, for one difference or several at once (parallel run D14 to D16).
export interface EcartChoisi {
  agent: number
  matricule: string
  agent_nom: string
  ecart: EcartDouble
}
const props = defineProps<{ mois: string; ecarts: EcartChoisi[] }>()
const emit = defineEmits<{ close: []; change: [texte: string] }>()

const cause = ref<CauseDouble | null>(null)
const motif = ref('')
const erreurs = ref<Record<string, string[]>>({})
const general = ref<string | null>(null)
const sending = ref(false)

/** The only one, to show its amounts and correct what is written. */
const seul = computed(() => (props.ecarts.length === 1 ? props.ecarts[0]! : null))
const ecrite = computed(() => seul.value?.ecart.explication ?? null)
const dejaEcrites = computed(() => props.ecarts.filter((e) => e.ecart.explication?.valable).length)
const parPoste = computed(() => {
  const postes = new Map<string, { libelle: string; agents: number[] }>()
  for (const e of props.ecarts) {
    const poste = postes.get(e.ecart.poste) ?? { libelle: e.ecart.libelle, agents: [] }
    poste.agents.push(e.agent)
    postes.set(e.ecart.poste, poste)
  }
  return postes
})

watch(
  () => props.ecarts,
  () => {
    cause.value = ecrite.value?.cause ?? null
    motif.value = ecrite.value?.motif ?? ''
    erreurs.value = {}
    general.value = null
  },
  { immediate: true },
)

const ouAbsent = (valeur: string | null) => (valeur === null ? 'absent' : `${montant(valeur)} USD`)

async function faire(appel: () => Promise<string>) {
  if (sending.value) return
  sending.value = true
  erreurs.value = {}
  general.value = null
  try {
    emit('change', await appel())
  } catch (e) {
    if (e instanceof ApiError) {
      erreurs.value = e.fieldErrors
      const connues = Boolean(e.fieldErrors.motif || e.fieldErrors.cause)
      general.value = messagesHorsChamps(e).join(' ') || (connues ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

function enregistrer() {
  if (!cause.value) {
    erreurs.value = { cause: ['Choisissez une cause.'] }
    return
  }
  const choix = { cause: cause.value, motif: motif.value.trim() }
  return faire(async () => {
    for (const [poste, { agents }] of parPoste.value) {
      await expliquer(props.mois, { poste, agents, ...choix })
    }
    return props.ecarts.length > 1 ? `${props.ecarts.length} écarts expliqués` : 'Écart expliqué'
  })
}

const retirer = () =>
  faire(async () => {
    await retirerExplication(ecrite.value!.id)
    return 'Explication retirée'
  })
</script>

<template>
  <Dialog
    :visible="ecarts.length > 0"
    modal
    :header="seul ? 'Expliquer l\'écart' : `Expliquer ${ecarts.length} écarts`"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="explication-dialog"
    @update:visible="emit('close')"
  >
    <form v-if="ecarts.length" class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="explication-refus">
        {{ general }}
      </Message>
      <template v-if="seul">
        <p>
          {{ seul.agent_nom }} <span class="sy-num">({{ seul.matricule }})</span>,
          {{ seul.ecart.libelle }}
        </p>
        <p class="sy-muted" data-test="explication-montants">
          Paie officielle : {{ ouAbsent(seul.ecart.officiel) }}. SyRH :
          {{ ouAbsent(seul.ecart.syrh) }}. Écart : {{ signe(seul.ecart.ecart) }} USD.
        </p>
      </template>
      <ul v-else class="postes" data-test="explication-postes">
        <li v-for="[poste, p] in parPoste" :key="poste">
          {{ p.libelle }} : {{ p.agents.length }} agent{{ p.agents.length > 1 ? 's' : '' }}
        </li>
      </ul>
      <Message
        v-if="ecrite && !ecrite.valable"
        severity="warn"
        :closable="false"
        data-test="explication-perimee"
      >
        Un des montants a changé depuis cette explication : relisez-la, puis enregistrez-la à
        nouveau.
      </Message>
      <Message
        v-else-if="!seul && dejaEcrites"
        severity="warn"
        :closable="false"
        data-test="explication-remplace"
      >
        {{ dejaEcrites }} écart{{ dejaEcrites > 1 ? 's ont' : ' a' }} déjà une explication : elle
        sera remplacée.
      </Message>
      <div class="champ">
        <label for="explication-cause">Cause</label>
        <Select
          v-model="cause"
          label-id="explication-cause"
          :options="CAUSES"
          option-label="label"
          option-value="value"
          placeholder="Choisir"
          aria-label="Cause"
          :invalid="Boolean(erreurs.cause)"
          data-test="explication-cause"
        />
        <small v-for="m in erreurs.cause" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="champ">
        <label for="explication-motif">Explication</label>
        <Textarea
          id="explication-motif"
          v-model="motif"
          rows="4"
          maxlength="500"
          auto-resize
          placeholder="Ce qui diffère, et ce qui a été corrigé ou décidé"
          :invalid="Boolean(erreurs.motif)"
          data-test="explication-motif"
        />
        <small v-for="m in erreurs.motif" :key="m" class="erreur" data-test="explication-erreur">
          {{ m }}
        </small>
      </div>
      <div class="actions">
        <Button
          v-if="ecrite"
          type="button"
          label="Retirer"
          icon="pi pi-trash"
          severity="danger"
          text
          :disabled="sending"
          class="retirer"
          data-test="explication-retirer"
          @click="retirer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="emit('close')" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="explication-enregistrer"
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
  gap: var(--sy-space-3);
}

.champ {
  gap: var(--sy-space-1);
}

.form p {
  margin: 0;
}

.postes {
  margin: 0;
  padding-left: var(--sy-space-4);
}

.erreur {
  color: var(--sy-danger);
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}

.retirer {
  margin-right: auto;
}
</style>
