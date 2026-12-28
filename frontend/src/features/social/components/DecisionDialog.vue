<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { montant } from '@/features/paie/api/calcul'
import { deciderLigne, type Facture, type Ligne } from '@/features/social/api/factures'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// What Social admits of a line, whatever the control says (dispute statement D1).
const props = defineProps<{ facture: Facture; ligne: Ligne | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const admis = ref<number | null>(null)
const motif = ref('')
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert || !props.ligne) return
  effacer()
  admis.value = Number(props.ligne.admis ?? props.ligne.montant)
  motif.value = props.ligne.motif_admis
})

async function enregistrer(valeur: string | null, texte: string) {
  const raison = valeur === null ? '' : motif.value.trim()
  if (!(await envoyer(() => deciderLigne(props.ligne!.id, valeur, raison)))) return
  visible.value = false
  emit('fait', texte)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Décider du montant admis"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="decision-dialog"
  >
    <form
      v-if="ligne"
      class="form"
      novalidate
      @submit.prevent="enregistrer((admis ?? 0).toFixed(2), 'Décision enregistrée.')"
    >
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <p>
        {{ ligne.patient }}, {{ ligne.libelle || ligne.code }} : {{ montant(ligne.montant) }}
        {{ facture.devise }} facturés.
      </p>
      <div class="champ">
        <label for="decision-admis">Montant admis ({{ facture.devise }})</label>
        <InputNumber
          v-model="admis"
          input-id="decision-admis"
          locale="fr-FR"
          :min="0"
          :max="Number(ligne.montant)"
          :min-fraction-digits="2"
          :max-fraction-digits="2"
          fluid
          :invalid="Boolean(errors.admis)"
          data-test="decision-admis"
        />
        <small class="sy-muted">Zéro pour refuser toute la ligne.</small>
        <small v-for="m in errors.admis" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="champ">
        <label for="decision-motif">Motif</label>
        <InputText
          id="decision-motif"
          v-model="motif"
          maxlength="255"
          autocomplete="off"
          :invalid="Boolean(errors.motif)"
          data-test="decision-motif"
        />
        <small class="sy-muted">Le prestataire le lira si un montant reste contesté.</small>
        <small v-for="m in errors.motif" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="actions">
        <Button
          v-if="ligne.admis !== null"
          label="Revenir au contrôle"
          severity="secondary"
          text
          type="button"
          :disabled="sending"
          data-test="decision-retirer"
          @click="enregistrer(null, 'Décision retirée.')"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="decision-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
