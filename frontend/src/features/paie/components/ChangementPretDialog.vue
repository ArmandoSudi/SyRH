<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { montant } from '@/features/paie/api/calcul'
import {
  changerPret,
  corrigerChangement,
  retirerChangement,
  type ChangementPret,
  type GenreChangement,
  type Pret,
} from '@/features/paie/api/prets'
import { usePretForm } from '@/features/paie/components/usePretForm'
import { decalerMois, localDate, nomMois, parseDate } from '@/shared/utils/dates'

// Suspending a loan, recording a repayment or stopping it, validated like the loan itself
// (advances and loans D13, D14).
const props = defineProps<{
  pret: Pret | null
  prochainMois: string
  /** The rejected change being corrected, or null for a new one. */
  changement: ChangementPret | null
}>()
const emit = defineEmits<{ close: []; fait: [texte: string] }>()

const GENRES: { value: GenreChangement; label: string }[] = [
  { value: 'suspension', label: 'Suspendre la retenue' },
  { value: 'remboursement', label: 'Remboursement anticipé' },
  { value: 'arret', label: 'Arrêter la retenue' },
]
const form = reactive({
  genre: 'suspension' as GenreChangement,
  premier: null as Date | null,
  mois: null as number | null,
  montant: null as number | null,
  recu: null as Date | null,
  motif: '',
})
const { erreur, general, sending, reset, envoyer } = usePretForm()

watch(
  () => props.pret,
  (pret) => {
    if (!pret) return
    const c = props.changement
    form.genre = c?.genre ?? 'suspension'
    form.premier = parseDate(`${c?.premier_mois ?? props.prochainMois}-01`)
    form.mois = c?.nombre_mois ?? 1
    form.montant = c?.montant ? Number(c.montant) : null
    form.recu = c?.recu_le ? parseDate(c.recu_le) : new Date()
    form.motif = c?.motif ?? ''
    reset()
  },
  { immediate: true },
)

const premierMois = computed(() => (form.premier ? localDate(form.premier).slice(0, 7) : null))
const reprise = computed(() =>
  premierMois.value && form.mois && form.mois > 0 && form.mois <= 24
    ? decalerMois(premierMois.value, form.mois)
    : null,
)

async function enregistrer() {
  const data = {
    genre: form.genre,
    motif: form.motif.trim(),
    ...(form.genre === 'suspension'
      ? { premier_mois: premierMois.value, nombre_mois: form.mois }
      : {}),
    ...(form.genre === 'remboursement'
      ? { montant: form.montant, recu_le: form.recu ? localDate(form.recu) : null }
      : {}),
  }
  const { changement, pret } = props
  const ok = await envoyer(() =>
    changement ? corrigerChangement(changement.id, data) : changerPret(pret!.id, data),
  )
  if (ok) emit('fait', 'Changement soumis à la validation')
}

async function retirer() {
  if (await envoyer(() => retirerChangement(props.changement!.id))) emit('fait', 'Saisie retirée')
}
</script>

<template>
  <Dialog
    :visible="pret !== null"
    modal
    :header="
      changement
        ? 'Corriger le changement rejeté'
        : pret?.nature === 'avance'
          ? 'Changer l\'avance'
          : 'Changer le prêt'
    "
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="changement-dialog"
    @update:visible="emit('close')"
  >
    <form v-if="pret" class="sy-form-pret" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="changement-refus">
        {{ general }}
      </Message>
      <p>
        {{ pret.agent_nom }} <span class="sy-num">({{ pret.matricule }})</span> :
        {{ pret.nature_libelle.toLowerCase() }} de
        <span class="sy-num">{{ montant(pret.montant) }} USD</span>, il reste
        <strong class="sy-num">{{ montant(pret.reste) }} USD</strong>.
      </p>
      <Message v-if="changement?.motif_rejet" severity="warn" :closable="false">
        Rejeté : « {{ changement.motif_rejet }} »
      </Message>
      <div class="champ">
        <label for="changement-genre">Changement</label>
        <Select
          v-model="form.genre"
          input-id="changement-genre"
          :options="GENRES"
          option-label="label"
          option-value="value"
          data-test="changement-genre"
        />
      </div>

      <div v-if="form.genre === 'suspension'" class="colonnes">
        <div class="champ">
          <label for="changement-premier">Premier mois suspendu</label>
          <DatePicker
            v-model="form.premier"
            input-id="changement-premier"
            view="month"
            date-format="mm/yy"
            show-icon
            icon-display="input"
            fluid
            :invalid="Boolean(erreur('premier_mois').length)"
            data-test="changement-premier"
          />
          <small v-for="m in erreur('premier_mois')" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="changement-mois">Nombre de mois</label>
          <InputNumber
            v-model="form.mois"
            input-id="changement-mois"
            :max-fraction-digits="0"
            locale="fr-FR"
            fluid
            :invalid="Boolean(erreur('nombre_mois').length)"
            data-test="changement-mois"
          />
          <small v-for="m in erreur('nombre_mois')" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <p v-if="form.genre === 'suspension' && reprise" class="sy-muted" data-test="reprise">
        La retenue reprend en {{ nomMois(reprise) }}. La dernière retenue est reportée d'autant.
      </p>

      <template v-if="form.genre === 'remboursement'">
        <div class="colonnes">
          <div class="champ">
            <label for="changement-montant">Montant reçu (USD)</label>
            <InputNumber
              v-model="form.montant"
              input-id="changement-montant"
              :max-fraction-digits="2"
              locale="fr-FR"
              fluid
              :invalid="Boolean(erreur('montant').length)"
              data-test="changement-montant"
            />
            <small v-for="m in erreur('montant')" :key="m" class="erreur">{{ m }}</small>
          </div>
          <div class="champ">
            <label for="changement-recu">Reçu le</label>
            <DatePicker
              v-model="form.recu"
              input-id="changement-recu"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              :show-on-focus="false"
              fluid
              :invalid="Boolean(erreur('recu_le').length)"
              data-test="changement-recu"
            />
            <small v-for="m in erreur('recu_le')" :key="m" class="erreur">{{ m }}</small>
          </div>
        </div>
        <p class="sy-muted">La mensualité ne change pas : la dernière retenue vient plus tôt.</p>
      </template>

      <p v-if="form.genre === 'arret'" class="sy-muted">
        Plus rien ne sera retenu. À utiliser pour un prêt saisi par erreur, ou quand l'ARPTC renonce
        à ce qui reste.
      </p>

      <div class="champ">
        <label for="changement-motif">Motif</label>
        <InputText
          id="changement-motif"
          v-model="form.motif"
          maxlength="255"
          placeholder="La décision ou la raison"
          :invalid="Boolean(erreur('motif').length)"
          data-test="changement-motif"
        />
        <small v-for="m in erreur('motif')" :key="m" class="erreur">{{ m }}</small>
      </div>
      <p class="sy-muted note">Le changement compte dès que votre supérieur l'a validé.</p>

      <div class="actions">
        <Button
          v-if="changement"
          type="button"
          label="Retirer la saisie"
          icon="pi pi-trash"
          severity="danger"
          text
          :disabled="sending"
          class="retirer"
          data-test="changement-retirer"
          @click="retirer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="emit('close')" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          type="submit"
          :loading="sending"
          data-test="changement-soumettre"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="./pret-form.css"></style>
