<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import {
  ajouterLigne,
  corrigerLigne,
  type Facture,
  type Ligne,
} from '@/features/social/api/factures'
import { localDate, parseDate } from '@/shared/utils/dates'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// A line typed as the provider wrote it, its mistakes included (invoice entry D4).
const props = defineProps<{ facture: Facture; ligne: Ligne | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const vide = () => ({
  numero_bon: '',
  patient: '',
  date_soins: null as Date | null,
  code: '',
  libelle: '',
  quantite: 1 as number | null,
  prix_unitaire: null as number | null,
  montant: null as number | null,
})
const form = ref(vide())
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    effacer()
    const l = props.ligne
    form.value = l
      ? {
          numero_bon: l.numero_bon,
          patient: l.patient,
          date_soins: parseDate(l.date_soins),
          code: l.code,
          libelle: l.libelle,
          quantite: Number(l.quantite),
          prix_unitaire: Number(l.prix_unitaire),
          montant: Number(l.montant),
        }
      : vide()
  },
  { immediate: true },
)
/** Said, never corrected: the control reports it. */
const calcul = computed(() => {
  const { quantite, prix_unitaire, montant } = form.value
  if (quantite === null || prix_unitaire === null || montant === null) return null
  const juste = Math.round(quantite * prix_unitaire * 100) / 100
  return juste === montant ? null : juste
})

const fixe = (n: number | null) => (n === null ? null : n.toFixed(2))
async function enregistrer() {
  const f = form.value
  const data = {
    numero_bon: f.numero_bon.trim(),
    patient: f.patient.trim(),
    date_soins: f.date_soins && localDate(f.date_soins),
    code: f.code.trim(),
    libelle: f.libelle.trim(),
    quantite: fixe(f.quantite),
    prix_unitaire: fixe(f.prix_unitaire),
    montant: fixe(f.montant),
  }
  const { ligne, facture } = props
  const fait = await envoyer(() =>
    ligne ? corrigerLigne(ligne.id, data) : ajouterLigne(facture.id, data),
  )
  if (!fait) return
  visible.value = false
  emit('fait', ligne ? 'Ligne corrigée.' : 'Ligne ajoutée.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="ligne ? 'Corriger la ligne' : 'Ajouter une ligne'"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '760px': '94vw' }"
    data-test="ligne-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="ligne-refus">
        {{ general }}
      </Message>
      <p class="sy-muted">
        Recopiez la facture telle qu'elle est, même si elle contient une erreur.
      </p>
      <div class="paire">
        <div class="champ">
          <label for="ligne-numero_bon">Numéro du bon (vide si absent)</label>
          <InputText
            id="ligne-numero_bon"
            v-model="form.numero_bon"
            maxlength="30"
            autocomplete="off"
            placeholder="BS/26/00001"
            :invalid="Boolean(errors.numero_bon)"
            data-test="ligne-numero_bon"
          />
          <small v-for="m in errors.numero_bon" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="ligne-date_soins">Date des soins</label>
          <DatePicker
            v-model="form.date_soins"
            input-id="ligne-date_soins"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="Boolean(errors.date_soins)"
            data-test="ligne-date_soins"
          />
          <small v-for="m in errors.date_soins" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="champ">
        <label for="ligne-patient">Patient</label>
        <InputText
          id="ligne-patient"
          v-model="form.patient"
          maxlength="310"
          autocomplete="off"
          :invalid="Boolean(errors.patient)"
          data-test="ligne-patient"
        />
        <small v-for="m in errors.patient" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="paire">
        <div class="champ">
          <label for="ligne-code">Code de l'acte</label>
          <InputText
            id="ligne-code"
            v-model="form.code"
            maxlength="30"
            autocomplete="off"
            :invalid="Boolean(errors.code)"
            data-test="ligne-code"
          />
          <small v-for="m in errors.code" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="ligne-libelle">Libellé de l'acte</label>
          <InputText
            id="ligne-libelle"
            v-model="form.libelle"
            maxlength="250"
            autocomplete="off"
            :invalid="Boolean(errors.libelle)"
            data-test="ligne-libelle"
          />
          <small v-for="m in errors.libelle" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="ligne-quantite">Quantité</label>
          <InputNumber
            v-model="form.quantite"
            input-id="ligne-quantite"
            locale="fr-FR"
            :min="0"
            :min-fraction-digits="0"
            :max-fraction-digits="2"
            fluid
            :invalid="Boolean(errors.quantite)"
            data-test="ligne-quantite"
          />
          <small v-for="m in errors.quantite" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="ligne-prix_unitaire">Prix unitaire ({{ facture.devise }})</label>
          <InputNumber
            v-model="form.prix_unitaire"
            input-id="ligne-prix_unitaire"
            locale="fr-FR"
            :min="0"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            fluid
            :invalid="Boolean(errors.prix_unitaire)"
            data-test="ligne-prix_unitaire"
          />
          <small v-for="m in errors.prix_unitaire" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="ligne-montant">Montant ({{ facture.devise }})</label>
          <InputNumber
            v-model="form.montant"
            input-id="ligne-montant"
            locale="fr-FR"
            :min="0"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            fluid
            :invalid="Boolean(errors.montant)"
            data-test="ligne-montant"
          />
          <small v-for="m in errors.montant" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <Message v-if="calcul !== null" severity="warn" :closable="false" data-test="ligne-calcul">
        Quantité × prix unitaire donne {{ calcul.toFixed(2).replace('.', ',') }}. Gardez le montant
        de la facture : l'écart sera signalé au contrôle.
      </Message>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="ligne-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
