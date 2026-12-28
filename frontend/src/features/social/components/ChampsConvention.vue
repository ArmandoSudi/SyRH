<script setup lang="ts">
import DatePicker from 'primevue/datepicker'
import InputText from 'primevue/inputtext'

import type { FieldErrors } from '@/shared/utils/http'

export interface FormConvention {
  numero: string
  debut: Date | null
  fin: Date | null
}

// The number and the dates of an agreement (hospitals and providers D7), typed with its provider
// or on their own.
const form = defineModel<FormConvention>({ required: true })
defineProps<{ errors: FieldErrors; prefixe?: string }>()
</script>

<template>
  <div class="champ">
    <label for="convention-numero">Numéro de la convention (facultatif)</label>
    <InputText
      id="convention-numero"
      v-model="form.numero"
      maxlength="50"
      autocomplete="off"
      data-test="convention-numero"
    />
    <small v-for="m in errors[`${prefixe ?? ''}numero`]" :key="m" class="erreur">{{ m }}</small>
  </div>
  <div class="paire">
    <div class="champ">
      <label for="convention-debut">Premier jour couvert</label>
      <DatePicker
        v-model="form.debut"
        input-id="convention-debut"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        :show-on-focus="false"
        :invalid="Boolean(errors[`${prefixe ?? ''}date_debut`])"
        data-test="convention-debut"
      />
      <small
        v-for="m in errors[`${prefixe ?? ''}date_debut`]"
        :key="m"
        class="erreur"
        data-test="erreur-debut"
        >{{ m }}</small
      >
    </div>
    <div class="champ">
      <label for="convention-fin">Dernier jour couvert (facultatif)</label>
      <DatePicker
        v-model="form.fin"
        input-id="convention-fin"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        :show-on-focus="false"
        :invalid="Boolean(errors[`${prefixe ?? ''}date_fin`])"
        data-test="convention-fin"
      />
      <small
        v-for="m in errors[`${prefixe ?? ''}date_fin`]"
        :key="m"
        class="erreur"
        data-test="erreur-fin"
        >{{ m }}</small
      >
    </div>
  </div>
  <p class="sy-muted note">
    Sans dernier jour, la convention court jusqu'à ce que vous en donniez un.
  </p>
</template>

<style scoped src="@/shared/forms/form.css"></style>
