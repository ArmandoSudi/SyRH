<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  chercher,
  fetchEtat,
  fetchEtatFichier,
  fetchEtats,
  type EtatPaie,
  type ListeEtats,
} from '@/features/paie/api/etats'
import EtatTableau from '@/features/paie/components/EtatTableau.vue'
import { normalise } from '@/features/referentiels/components/tree'
import { messagesErreur } from '@/features/validations/components/statuts'
import { nomMois } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

// « États et déclarations »: the registers of a month and the figures to declare, from the saved
// payslips, on the screen and as files (registers and returns D1, D2, D15 to D17).
const liste = ref<ListeEtats | null>(null)
const mois = ref<string | null>(null)
const code = ref<string>('journal')
const etat = ref<EtatPaie | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const recherche = ref('')

const capitale = (nom: string) => nom.charAt(0).toUpperCase() + nom.slice(1)
const choixMois = computed(() =>
  (liste.value?.mois ?? []).map((m) => ({
    value: m.mois,
    label: capitale(nomMois(m.mois)) + (m.provisoire ? ' (provisoire)' : ''),
  })),
)
const choixEtats = computed(() => {
  const etats = liste.value?.etats ?? []
  return [
    { label: 'Registres', items: etats.filter((e) => !e.declaration) },
    { label: 'Déclarations', items: etats.filter((e) => e.declaration) },
  ]
})
const declaration = computed(
  () => liste.value?.etats.find((e) => e.code === code.value)?.declaration ?? false,
)
const tableaux = computed(() =>
  (etat.value?.tableaux ?? []).map((tableau) => ({
    tableau,
    rangs: chercher(tableau.rangs, recherche.value, normalise),
  })),
)

onMounted(async () => {
  try {
    liste.value = await fetchEtats()
    mois.value = liste.value.mois[0]?.mois ?? null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  if (!mois.value) loading.value = false
})

let appel = 0
watch([mois, code], async () => {
  if (!mois.value) return
  const n = ++appel
  loading.value = true
  error.value = null
  refus.value = null
  try {
    const recu = await fetchEtat(code.value, mois.value)
    if (n === appel) etat.value = recu
  } catch (e) {
    if (n !== appel) return
    etat.value = null
    error.value = messagesErreur(e).join(' ')
  } finally {
    if (n === appel) loading.value = false
  }
})

/** No line breaks inside « », nor before a colon. */
const lie = (texte: string) => texte.replace(/« /g, '«\u00a0').replace(/ ([»:›])/g, '\u00a0$1')

const enCours = ref<'pdf' | 'excel' | null>(null)
const refus = ref<string | null>(null)
async function exporter(format: 'pdf' | 'excel') {
  if (enCours.value || !mois.value) return
  enCours.value = format
  refus.value = null
  try {
    telecharger(await fetchEtatFichier(code.value, mois.value, format))
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    enCours.value = null
  }
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="etats-error">
    Cet état n'a pas pu être chargé : {{ error }}
  </Message>
  <p v-if="liste && !choixMois.length" class="sy-muted empty" data-test="etats-sans-mois">
    Aucun mois n'a encore de chiffres : les états existent dès que la clôture d'un mois est soumise.
  </p>

  <template v-if="choixMois.length">
    <div class="toolbar" role="search" aria-label="Choisir le mois et l'état">
      <label class="field">
        <span class="sy-muted">Mois</span>
        <Select
          v-model="mois"
          :options="choixMois"
          option-label="label"
          option-value="value"
          aria-label="Mois"
          data-test="etats-mois"
        />
      </label>
      <label class="field">
        <span class="sy-muted">État</span>
        <Select
          v-model="code"
          :options="choixEtats"
          option-label="libelle"
          option-value="code"
          option-group-label="label"
          option-group-children="items"
          scroll-height="24rem"
          aria-label="État"
          data-test="etats-code"
        />
      </label>
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="recherche"
          placeholder="Agent, service ou rubrique"
          aria-label="Chercher dans cet état"
          data-test="etats-recherche"
        />
      </IconField>
      <div class="fichiers">
        <Button
          label="PDF"
          icon="pi pi-file-pdf"
          severity="secondary"
          outlined
          size="small"
          aria-label="Télécharger cet état en PDF"
          :loading="enCours === 'pdf'"
          data-test="etats-pdf"
          @click="exporter('pdf')"
        />
        <Button
          label="Excel"
          icon="pi pi-file-excel"
          severity="secondary"
          outlined
          size="small"
          aria-label="Télécharger cet état en Excel"
          :loading="enCours === 'excel'"
          data-test="etats-excel"
          @click="exporter('excel')"
        />
      </div>
    </div>
    <small v-if="refus" class="erreur" role="alert" data-test="etats-refus">{{ refus }}</small>

    <p v-if="loading && !etat" class="sy-muted empty">Lecture des bulletins…</p>
    <div v-if="etat" :class="{ attente: loading }" :aria-busy="loading">
      <Message
        v-if="etat.provisoire"
        severity="info"
        :closable="false"
        class="message"
        data-test="etats-provisoire"
      >
        Chiffres provisoires : la clôture de ce mois n'est pas encore approuvée.
      </Message>
      <Message
        v-for="avis in etat.avis"
        :key="avis"
        severity="warn"
        :closable="false"
        class="message"
        data-test="etats-avis"
      >
        {{ lie(avis) }}
      </Message>
      <p v-if="declaration" class="sy-muted note" data-test="etats-note">
        Chiffres à recopier sur le formulaire de l'organisme. SyRH n'envoie rien.
      </p>
      <EtatTableau
        v-for="t in tableaux"
        :key="`${etat.code}-${t.tableau.titre}`"
        :tableau="t.tableau"
        :rangs="t.rangs"
      />
    </div>
  </template>
</template>

<style scoped>
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.field > span:first-child {
  font-size: 0.85rem;
}

.search {
  min-width: 16rem;
}

.search :deep(input) {
  width: 100%;
}

.fichiers {
  display: flex;
  gap: var(--sy-space-2);
  margin-left: auto;
}

.message {
  margin-top: var(--sy-space-3);
}

.note {
  margin: var(--sy-space-3) 0 0;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.attente {
  opacity: 0.6;
}

@media (max-width: 640px) {
  .field,
  .search {
    flex: 1 1 100%;
    min-width: 0;
  }
}
</style>
