<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useTemplateRef, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import {
  corrigerEnTete,
  creerEnTete,
  fetchSpecimen,
  type EnTete,
  type EnTeteSaisi,
} from '@/features/paie/api/bulletins'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * A new header of the payslip, or the correction of one (payslip D16 to D20). « Aperçu » shows an
 * invented payslip before saving, since a closed month locks its header.
 */
const props = defineProps<{
  /** The version corrected; null for a new one. */
  version: EnTete | null
  /** The address a new version starts from: the latest one's. */
  depart: EnTete | null
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [version: EnTete] }>()

const dateEffet = ref<Date | null>(null)
const adresse = ref('')
const logo = ref<File | null>(null)
const logoArptc = ref(false)
const errors = ref<FieldErrors>({})
const topError = ref<string | null>(null)
const enCours = ref<'apercu' | 'enregistrement' | null>(null)
const apercu = ref<string | null>(null)
const input = useTemplateRef<HTMLInputElement>('input')

/** The logo the payslips would print. */
const choisi = computed(() => {
  if (logo.value) return logo.value.name
  return props.version?.logo && !logoArptc.value ? 'Autre logo, déjà enregistré' : "Logo de l'ARPTC"
})
const autreLogo = computed(() => Boolean(logo.value || (props.version?.logo && !logoArptc.value)))

watch(visible, (open) => {
  if (!open) return
  dateEffet.value = props.version ? parseDate(props.version.date_effet) : null
  adresse.value = (props.version ?? props.depart)?.adresse ?? ''
  logo.value = null
  logoArptc.value = false
  errors.value = {}
  topError.value = null
})

function choisir(event: Event) {
  const champ = event.target as HTMLInputElement
  logo.value = champ.files?.[0] ?? logo.value
  champ.value = '' // so that the same file can be chosen again
  logoArptc.value = false
  errors.value = { ...errors.value, logo: [] }
}

function revenirAuLogo() {
  logo.value = null
  logoArptc.value = true
}

const saisi = (): EnTeteSaisi => ({
  date_effet: dateEffet.value ? localDate(dateEffet.value) : null,
  adresse: adresse.value,
  logo: logo.value,
  logo_arptc: logoArptc.value,
})

async function tenter(quoi: 'apercu' | 'enregistrement', faire: () => Promise<void>) {
  if (enCours.value) return
  enCours.value = quoi
  errors.value = {}
  topError.value = null
  try {
    await faire()
  } catch (e) {
    if (!(e instanceof ApiError)) {
      topError.value = "Le serveur n'a pas pu être joint. Réessayez dans un instant."
    } else {
      errors.value = e.fieldErrors
      topError.value =
        messagesHorsChamps(e).join(' ') ||
        (Object.keys(e.fieldErrors).length ? null : 'Enregistrement impossible pour le moment.')
    }
  } finally {
    enCours.value = null
  }
}

const voir = () =>
  tenter('apercu', async () => {
    const { contenu } = await fetchSpecimen(saisi(), props.version?.id ?? null)
    fermerApercu()
    apercu.value = URL.createObjectURL(contenu)
  })

const enregistrer = () =>
  tenter('enregistrement', async () => {
    const version = props.version
      ? await corrigerEnTete(props.version.id, saisi())
      : await creerEnTete(saisi())
    visible.value = false
    emit('enregistre', version)
  })

function fermerApercu() {
  if (apercu.value) URL.revokeObjectURL(apercu.value)
  apercu.value = null
}
onBeforeUnmount(fermerApercu)
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="version ? 'Corriger l’en-tête du bulletin' : 'Nouvel en-tête du bulletin'"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="en-tete-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="topError" severity="error" :closable="false" data-test="en-tete-erreur">
        {{ topError }}
      </Message>

      <div class="champ">
        <label for="en-tete-date">Date d’effet <span aria-hidden="true">*</span></label>
        <DatePicker
          v-model="dateEffet"
          input-id="en-tete-date"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :show-on-focus="false"
          :invalid="Boolean(errors.date_effet)"
          data-test="en-tete-date"
        />
        <small v-for="m in errors.date_effet" :key="m" class="erreur" data-test="erreur-date">
          {{ m }}
        </small>
      </div>

      <div class="champ">
        <label for="en-tete-adresse">Adresse <span aria-hidden="true">*</span></label>
        <Textarea
          id="en-tete-adresse"
          v-model="adresse"
          rows="4"
          :invalid="Boolean(errors.adresse)"
          data-test="en-tete-saisie-adresse"
        />
        <small class="sy-muted">Quatre lignes au plus, imprimées comme vous les écrivez.</small>
        <small v-for="m in errors.adresse" :key="m" class="erreur" data-test="erreur-adresse">
          {{ m }}
        </small>
      </div>

      <div class="champ">
        <span id="en-tete-logo" class="label">Logo</span>
        <p class="choisi" data-test="en-tete-logo-choisi">{{ choisi }}</p>
        <!-- The native button speaks the browser's language: a French one opens it. -->
        <input
          ref="input"
          type="file"
          accept="image/png,image/jpeg"
          aria-labelledby="en-tete-logo"
          class="file"
          tabindex="-1"
          data-test="en-tete-fichier"
          @change="choisir"
        />
        <div class="boutons">
          <Button
            type="button"
            label="Choisir un autre logo"
            icon="pi pi-image"
            severity="secondary"
            outlined
            size="small"
            data-test="en-tete-choisir"
            @click="input?.click()"
          />
          <Button
            v-if="autreLogo"
            type="button"
            label="Remettre le logo de l’ARPTC"
            severity="secondary"
            text
            size="small"
            data-test="en-tete-logo-arptc"
            @click="revenirAuLogo"
          />
        </div>
        <small class="sy-muted">PNG ou JPEG, 1 Mo au plus.</small>
        <small v-for="m in errors.logo" :key="m" class="erreur" data-test="erreur-logo">
          {{ m }}
        </small>
      </div>

      <p class="sy-muted avertissement">
        Vérifiez l’aperçu avant d’enregistrer : dès qu’un mois clôturé porte cet en-tête, il ne se
        corrige plus.
      </p>

      <div class="actions">
        <Button
          type="button"
          label="Annuler"
          severity="secondary"
          text
          data-test="en-tete-annuler"
          @click="visible = false"
        />
        <Button
          type="button"
          label="Aperçu"
          icon="pi pi-eye"
          severity="secondary"
          outlined
          :loading="enCours === 'apercu'"
          data-test="en-tete-apercu"
          @click="voir"
        />
        <Button
          type="submit"
          label="Enregistrer"
          icon="pi pi-check"
          :loading="enCours === 'enregistrement'"
          data-test="en-tete-enregistrer"
        />
      </div>
    </form>
  </Dialog>

  <Dialog
    :visible="apercu !== null"
    modal
    header="Aperçu du bulletin"
    :draggable="false"
    :style="{ width: '54rem' }"
    :breakpoints="{ '900px': '96vw' }"
    data-test="en-tete-apercu-dialog"
    @update:visible="fermerApercu"
  >
    <iframe
      v-if="apercu"
      :src="`${apercu}#navpanes=0`"
      title="Spécimen du bulletin de paie"
      class="pdf"
      data-test="en-tete-pdf"
    />
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.champ {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.champ label,
.label {
  font-size: 0.85rem;
  font-weight: 500;
}

.file {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.choisi,
.avertissement {
  margin: 0;
}

.avertissement {
  font-size: 0.85rem;
}

.boutons {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
}

.erreur {
  color: var(--p-red-500, #d33);
  font-size: 0.8rem;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}

.pdf {
  display: block;
  width: 100%;
  height: 75vh;
  border: 0;
}
</style>
