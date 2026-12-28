<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'

import {
  corrigerTypeSoin,
  creerTypeSoin,
  fetchTypesSoin,
  type TypeSoin,
} from '@/features/social/api/bons'
import { messagesErreur } from '@/features/validations/components/statuts'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// The care types: added, renamed, closed or offered again, never deleted (care vouchers D11).
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ change: [] }>()

const types = ref<TypeSoin[]>([])
const loading = ref(false)
const erreurListe = ref<string | null>(null)
/** The type being renamed; null when the form adds one. */
const renomme = ref<TypeSoin | null>(null)
const nom = ref('')
const { errors, general, sending, effacer, envoyer } = useEnvoi()

async function charger() {
  loading.value = true
  erreurListe.value = null
  try {
    types.value = await fetchTypesSoin()
  } catch (e) {
    erreurListe.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
function choisir(type: TypeSoin | null) {
  effacer()
  renomme.value = type
  nom.value = type?.nom ?? ''
}
watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    choisir(null)
    void charger()
  },
  { immediate: true },
)

async function faire(appel: () => Promise<unknown>) {
  if (!(await envoyer(appel))) return false
  await charger()
  emit('change')
  return true
}
async function enregistrer() {
  const type = renomme.value
  const fait = await faire(() =>
    type ? corrigerTypeSoin(type.id, { nom: nom.value }) : creerTypeSoin(nom.value),
  )
  if (fait) choisir(null)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Types de soin"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '600px': '94vw' }"
    data-test="types-dialog"
  >
    <div class="form">
      <p class="sy-muted note">
        Un type fermé n'est plus proposé pour un nouveau bon ; il reste sur les bons déjà émis.
      </p>
      <Message v-if="erreurListe" severity="error" :closable="false">{{ erreurListe }}</Message>
      <p v-else-if="!types.length" class="sy-muted">
        {{ loading ? 'Chargement…' : 'Aucun type de soin.' }}
      </p>
      <ul v-else>
        <li v-for="type in types" :key="type.id" data-test="type-soin">
          <span class="nom">{{ type.nom }}</span>
          <label class="propose">
            <ToggleSwitch
              :model-value="type.propose"
              :disabled="sending"
              :aria-label="`Proposer ${type.nom}`"
              data-test="type-propose"
              @update:model-value="
                (v: boolean) => faire(() => corrigerTypeSoin(type.id, { propose: v }))
              "
            />
            {{ type.propose ? 'Proposé' : 'Fermé' }}
          </label>
          <Button
            icon="pi pi-pencil"
            severity="secondary"
            text
            rounded
            :aria-label="`Renommer ${type.nom}`"
            data-test="type-renommer"
            @click="choisir(type)"
          />
        </li>
      </ul>
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <form class="ajout" novalidate @submit.prevent="enregistrer">
        <div class="champ">
          <label for="type-nom">{{
            renomme ? `Renommer « ${renomme.nom} »` : 'Nouveau type'
          }}</label>
          <InputText
            id="type-nom"
            v-model="nom"
            maxlength="100"
            autocomplete="off"
            :invalid="Boolean(errors.nom)"
            data-test="type-nom"
          />
          <small v-for="m in errors.nom" :key="m" class="erreur" data-test="erreur-nom">{{
            m
          }}</small>
        </div>
        <div class="actions">
          <Button
            v-if="renomme"
            label="Annuler"
            severity="secondary"
            text
            type="button"
            @click="choisir(null)"
          />
          <Button
            :label="renomme ? 'Renommer' : 'Ajouter'"
            type="submit"
            :loading="sending"
            data-test="type-enregistrer"
          />
        </div>
      </form>
    </div>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  align-items: center;
  gap: var(--sy-space-3);
  padding: var(--sy-space-1) 0;
  border-bottom: 1px solid var(--sy-border);
}

.nom {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}

.propose {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
  min-width: 7rem;
  font-size: 0.9rem;
}

.ajout {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
}
</style>
