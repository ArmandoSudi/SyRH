<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'

import { montant } from '@/features/paie/api/calcul'
import {
  annulerDecompte,
  fetchDecompte,
  type AyantDroit,
  type PaieDecompte as Paie,
  type Sortant,
} from '@/features/paie/api/decomptes'
import PaieDecompte from '@/features/paie/components/PaieDecompte.vue'
import { usePretForm } from '@/features/paie/components/usePretForm'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

// A final settlement with the pay of its month, and its cancellation while it is not paid (final
// settlement D5, D16).
const props = defineProps<{ sortant: Sortant | null; severite: string; peutSaisir: boolean }>()
const emit = defineEmits<{ close: []; fait: [texte: string] }>()

const paie = ref<Paie | null>(null)
const heritiers = ref<AyantDroit[]>([])
const charge = ref(false)
const error = ref<string | null>(null)
const annulation = ref(false)
const motif = ref('')
const { erreur, general, sending, reset, envoyer } = usePretForm()

const decompte = computed(() => props.sortant?.decompte ?? null)

watch(
  () => props.sortant?.id,
  async (id) => {
    paie.value = null
    heritiers.value = []
    error.value = null
    charge.value = false
    annulation.value = false
    motif.value = ''
    reset()
    if (!id) return
    try {
      const lu = await fetchDecompte(id)
      if (props.sortant?.id !== id) return
      paie.value = lu.paie
      heritiers.value = lu.ayants_droit
      charge.value = true
    } catch (e) {
      if (props.sortant?.id === id) error.value = messagesErreur(e).join(' ')
    }
  },
  { immediate: true },
)

async function annuler() {
  if (await envoyer(() => annulerDecompte(props.sortant!.id!, motif.value.trim())))
    emit('fait', 'Décompte final annulé')
}
</script>

<template>
  <Dialog
    :visible="sortant !== null"
    modal
    :header="sortant ? `Décompte final — ${sortant.agent_nom}` : ''"
    :draggable="false"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="decompte-detail"
    @update:visible="emit('close')"
  >
    <div v-if="sortant && decompte" class="detail">
      <div class="tete">
        <Tag :value="sortant.etat_libelle" :severity="severite" />
        <span>
          Dernier jour de service le {{ formatDate(sortant.sortie.date) }} ·
          {{ sortant.sortie.motif }}
        </span>
      </div>
      <p v-if="decompte.motif_annulation">Annulé : « {{ decompte.motif_annulation }} »</p>
      <p>
        {{ decompte.jours_conge.toLocaleString('fr-FR') }}
        {{ decompte.jours_conge >= 2 ? 'jours' : 'jour' }} de congé à payer<template
          v-if="decompte.solde_conge !== null"
        >
          pour un solde de {{ decompte.solde_conge.toLocaleString('fr-FR') }}</template
        ><template v-if="decompte.motif_conge"> : « {{ decompte.motif_conge }} »</template>.
        <span v-if="decompte.auteur" class="sy-muted">Saisi par {{ decompte.auteur }}.</span>
      </p>
      <Message v-if="sortant.sortie.deces" severity="info" :closable="false">
        À payer aux ayants droit, hors de l'ordre de virement<template v-if="heritiers.length">
          : {{ heritiers.map((h) => `${h.nom} (${h.lien.toLowerCase()})`).join(', ') }}</template
        >.
      </Message>

      <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
      <PaieDecompte v-else-if="paie" :paie="paie" />
      <ul v-else-if="charge && decompte.lignes.length">
        <li v-for="l in decompte.lignes" :key="l.rubrique">
          {{ l.libelle }} : <span class="sy-num">{{ montant(l.montant) }} USD</span>, «
          {{ l.motif }} »
        </li>
      </ul>
      <p v-else-if="!charge" class="sy-muted">Chargement…</p>

      <template v-if="peutSaisir && sortant.etat === 'a_payer'">
        <form
          v-if="annulation"
          class="sy-form-pret"
          data-test="decompte-annulation"
          @submit.prevent="annuler"
        >
          <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
          <div class="champ">
            <label for="annulation-motif">Motif de l'annulation</label>
            <InputText
              id="annulation-motif"
              v-model="motif"
              maxlength="255"
              :invalid="Boolean(erreur('motif').length)"
              data-test="annulation-motif"
            />
            <small v-for="m in erreur('motif')" :key="m" class="erreur">{{ m }}</small>
          </div>
          <div class="actions">
            <Button
              label="Garder le décompte"
              severity="secondary"
              text
              type="button"
              @click="annulation = false"
            />
            <Button
              label="Annuler le décompte"
              severity="danger"
              type="submit"
              :loading="sending"
              data-test="annulation-confirmer"
            />
          </div>
        </form>
        <div v-else class="actions">
          <Button
            label="Annuler ce décompte"
            icon="pi pi-times"
            severity="secondary"
            outlined
            data-test="decompte-annuler"
            @click="annulation = true"
          />
        </div>
      </template>
    </div>
  </Dialog>
</template>

<style scoped src="./pret-form.css"></style>
<style scoped>
.detail {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.detail p {
  margin: 0;
}

.tete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

ul {
  margin: 0;
  padding-left: var(--sy-space-4);
}
</style>
