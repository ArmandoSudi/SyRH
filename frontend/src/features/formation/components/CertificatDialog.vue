<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { ACCEPT, checkFile } from '@/features/agents/components/documents'
import {
  joindreCertificat,
  type Participant,
  type SessionDetail,
} from '@/features/formation/api/sessions'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** The certificate of an agent, kept with the documents of their file (training results D5). */
const props = defineProps<{ participant: Participant | null; session: SessionDetail }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

const intitule = ref('')
const fichier = ref<File | null>(null)
const type = ref<number | null>(null)
const champ = ref<HTMLInputElement | null>(null)
const types = computed(() => props.session.types_certificat)
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  intitule.value = props.participant?.certificat_intitule || props.session.formation_intitule
  fichier.value = null
  type.value = types.value.length === 1 ? types.value[0]!.id : null
})

function choisir(event: Event) {
  fichier.value = (event.target as HTMLInputElement).files?.[0] ?? null
  const message = fichier.value ? checkFile(fichier.value, null) : null
  errors.value = { ...errors.value, fichier: message ? [message] : [] }
}

async function enregistrer() {
  const p = props.participant!
  const envoi = () => joindreCertificat(p.id, intitule.value, fichier.value, type.value)
  if (!(await envoyer(envoi))) return
  visible.value = false
  emit('fait')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Certificat ou diplôme"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="certificat-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <p>
        Le fichier rejoint les pièces du dossier de <strong>{{ participant?.agent_nom }}</strong
        >.
      </p>
      <div class="champ">
        <label for="certificat-intitule">Intitulé</label>
        <InputText
          id="certificat-intitule"
          v-model="intitule"
          maxlength="150"
          autocomplete="off"
          :invalid="Boolean(errors.intitule?.length)"
          data-test="certificat-intitule"
        />
        <small v-for="m in errors.intitule" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div v-if="types.length > 1" class="champ">
        <label for="certificat-type">Type de pièce</label>
        <Select
          v-model="type"
          label-id="certificat-type"
          aria-label="Type de pièce"
          :options="types"
          option-label="nom"
          option-value="id"
          placeholder="Choisir un type"
          :invalid="Boolean(errors.type_document?.length)"
          data-test="certificat-type"
        />
        <small v-for="m in errors.type_document" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="champ">
        <span id="certificat-fichier">Fichier</span>
        <!-- The native button speaks the browser's language: a French one opens it. -->
        <input
          ref="champ"
          type="file"
          :accept="ACCEPT"
          aria-labelledby="certificat-fichier"
          class="natif"
          tabindex="-1"
          data-test="certificat-fichier"
          @change="choisir"
        />
        <div class="fichier">
          <Button
            :label="
              fichier || participant?.certificat ? 'Changer de fichier' : 'Choisir un fichier'
            "
            icon="pi pi-paperclip"
            severity="secondary"
            outlined
            size="small"
            type="button"
            @click="champ?.click()"
          />
          <span class="sy-muted nom-fichier">
            {{ fichier?.name ?? participant?.certificat?.nom ?? 'PDF, JPEG ou PNG' }}
          </span>
        </div>
        <small v-for="m in errors.fichier" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="certificat-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.natif {
  display: none;
}

.fichier {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.nom-fichier {
  overflow-wrap: anywhere;
}
</style>
