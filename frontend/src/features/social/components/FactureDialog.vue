<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  corrigerFacture,
  creerFacture,
  fetchModeleFacture,
  type Facture,
} from '@/features/social/api/factures'
import type { Prestataire } from '@/features/social/api/prestataires'
import { DEVISES, type Devise } from '@/features/social/api/tarifs'
import { localDate, parseDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

import ChoixFichier from './ChoixFichier.vue'
import ErreursFichier from './ErreursFichier.vue'
import { useEnvoi } from '@/shared/forms/useEnvoi'
import { useFichier } from './useFichier'

// The header of an invoice, new or corrected; a new one may bring its lines in a file (invoice entry
// D1, D6).
const props = defineProps<{ facture: Facture | null; prestataires: Prestataire[] }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string, facture: Facture] }>()

const vide = () => ({
  prestataire: null as number | null,
  numero: '',
  mois: null as Date | null,
  date_facture: null as Date | null,
  devise: 'USD' as Devise | null,
  total: null as number | null,
})
const form = ref(vide())
const fichier = ref<File | null>(null)
const { errors, general, sending, effacer, envoyer } = useEnvoi()
const { erreurs, envoyerFichier } = useFichier(envoyer)
watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    effacer()
    erreurs.value = fichier.value = null
    const f = props.facture
    form.value = f
      ? {
          prestataire: f.prestataire,
          numero: f.numero,
          mois: parseDate(`${f.mois}-01`),
          date_facture: parseDate(f.date_facture),
          devise: f.devise,
          total: Number(f.total_annonce),
        }
      : vide()
  },
  { immediate: true },
)
const aDesLignes = computed(() => (props.facture?.nombre ?? 0) > 0)

async function enregistrer() {
  const { prestataire, numero, mois, date_facture, devise, total } = form.value
  const data = {
    prestataire,
    numero: numero.trim(),
    mois: mois && localDate(mois).slice(0, 7),
    date_facture: date_facture && localDate(date_facture),
    devise,
    total_annonce: total === null ? null : total.toFixed(2),
  }
  let faite: Facture | null = null
  const fait = await envoyerFichier(async () => {
    faite = props.facture
      ? await corrigerFacture(props.facture.id, data)
      : await creerFacture(data, fichier.value)
  })
  if (!fait || !faite) return
  visible.value = false
  emit('fait', props.facture ? 'Facture corrigée.' : 'Facture enregistrée.', faite)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="facture ? `Corriger la facture ${facture.numero}` : 'Nouvelle facture'"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '760px': '94vw' }"
    data-test="facture-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <div class="paire">
        <div class="champ">
          <label for="facture-prestataire">Prestataire</label>
          <Select
            v-model="form.prestataire"
            label-id="facture-prestataire"
            :options="prestataires"
            option-label="nom"
            option-value="id"
            filter
            placeholder="Choisir"
            aria-label="Prestataire"
            :disabled="aDesLignes"
            :invalid="Boolean(errors.prestataire)"
            data-test="facture-prestataire"
          />
          <small v-if="aDesLignes" class="sy-muted">
            La facture a des lignes : son prestataire ne change plus.
          </small>
          <small v-for="m in errors.prestataire" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="facture-numero">Numéro de la facture</label>
          <InputText
            id="facture-numero"
            v-model="form.numero"
            maxlength="50"
            autocomplete="off"
            :invalid="Boolean(errors.numero)"
            data-test="facture-numero"
          />
          <small v-for="m in errors.numero" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="facture-mois">Mois facturé</label>
          <DatePicker
            v-model="form.mois"
            input-id="facture-mois"
            view="month"
            date-format="MM yy"
            show-icon
            icon-display="input"
            :invalid="Boolean(errors.mois)"
            data-test="facture-mois"
          />
          <small v-for="m in errors.mois" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="facture-date">Date de la facture</label>
          <DatePicker
            v-model="form.date_facture"
            input-id="facture-date"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="Boolean(errors.date_facture)"
            data-test="facture-date"
          />
          <small v-for="m in errors.date_facture" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="facture-total">Total écrit sur la facture</label>
          <InputNumber
            v-model="form.total"
            input-id="facture-total"
            locale="fr-FR"
            :min="0"
            :max="999999999999.99"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            fluid
            :invalid="Boolean(errors.total_annonce)"
            data-test="facture-total"
          />
          <small v-for="m in errors.total_annonce" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="facture-devise">Devise</label>
          <Select
            v-model="form.devise"
            label-id="facture-devise"
            :options="DEVISES"
            aria-label="Devise"
            :invalid="Boolean(errors.devise)"
            data-test="facture-devise"
          />
          <small v-for="m in errors.devise" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>

      <template v-if="!facture">
        <p class="sy-muted">
          Les lignes viennent d'un fichier Excel au modèle de SyRH, ou se saisissent ensuite une par
          une.
        </p>
        <Button
          v-if="form.prestataire"
          label="Modèle vide"
          icon="pi pi-download"
          severity="secondary"
          outlined
          size="small"
          type="button"
          class="modele"
          data-test="facture-modele"
          @click="envoyer(async () => telecharger(await fetchModeleFacture(form.prestataire!)))"
        />
        <ChoixFichier
          v-model="fichier"
          libelle="Lignes de la facture"
          nom="facture"
          :disabled="sending"
        />
      </template>
      <Message
        v-if="general || errors.fichier"
        severity="error"
        :closable="false"
        data-test="facture-refus"
      >
        {{ [general, ...(errors.fichier ?? [])].filter(Boolean).join(' ') }}
      </Message>
      <ErreursFichier v-if="erreurs" :erreurs="erreurs" nom="facture" />

      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="facture-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.modele {
  align-self: flex-start;
}
</style>
