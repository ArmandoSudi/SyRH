<script setup lang="ts">
import { ref } from 'vue'
import Button from 'primevue/button'

// An Excel file to import. The same file, corrected, can be chosen again.
defineProps<{ libelle: string; nom: string; disabled?: boolean }>()
const fichier = defineModel<File | null>({ required: true })

const input = ref<HTMLInputElement | null>(null)
function choisir(event: Event) {
  const champ = event.target as HTMLInputElement
  const choisi = champ.files?.[0]
  if (choisi) fichier.value = choisi
  champ.value = ''
}
</script>

<template>
  <div class="ligne">
    <input
      ref="input"
      type="file"
      accept=".xlsx"
      hidden
      :aria-label="libelle"
      :data-test="`${nom}-fichier`"
      @change="choisir"
    />
    <Button
      :label="fichier ? 'Choisir un autre fichier' : 'Choisir le fichier'"
      icon="pi pi-paperclip"
      severity="secondary"
      outlined
      type="button"
      :disabled="disabled"
      @click="input?.click()"
    />
    <span v-if="fichier" class="sy-muted nom">{{ fichier.name }}</span>
  </div>
</template>

<style scoped>
.ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.nom {
  overflow-wrap: anywhere;
}
</style>
