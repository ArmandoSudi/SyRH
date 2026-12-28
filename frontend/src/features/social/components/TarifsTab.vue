<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchPrestataires, type Prestataire } from '@/features/social/api/prestataires'
import {
  annulerGrille,
  fetchEcarts,
  fetchExcel,
  fetchGrille,
  fetchGrilles,
  type Ecarts,
  type Grille,
  type GrilleDetail,
} from '@/features/social/api/tarifs'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

import ActesTable from './ActesTable.vue'
import ConfirmerDialog from './ConfirmerDialog.vue'
import DateGrilleDialog from './DateGrilleDialog.vue'
import EcartsGrille from './EcartsGrille.vue'
import NouvelleGrilleDialog from './NouvelleGrilleDialog.vue'

/**
 * « Social › Tarifs » (tariff grid D21): a provider, one of its versions, its acts or what it
 * changes. Social writes; the Direction RH reads and downloads.
 */
const prestataireId = defineModel<number | null>('prestataire', { required: true })
const auth = useAuthStore()
const toast = useToast()

const prestataires = ref<Prestataire[]>([])
const grilles = ref<Grille[]>([])
const grille = ref<GrilleDetail | null>(null)
const ecarts = ref<Ecarts | null>(null)
const vue = ref<'actes' | 'changements'>('actes')
const loading = ref(true)
const error = ref<string | null>(null)
const prestataire = computed(() => prestataires.value.find((p) => p.id === prestataireId.value))

// Only the latest choice may fill the screen.
let latest = 0
async function chargement(appel: (actuel: () => boolean) => Promise<void>) {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    await appel(() => call === latest)
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}

async function ouvrir(id: number | undefined, actuel: () => boolean) {
  const lue = id === undefined ? null : await fetchGrille(id)
  const changements = lue && vue.value === 'changements' ? await fetchEcarts(lue.id) : null
  if (!actuel()) return
  grille.value = lue
  ecarts.value = changements
}
const choisir = (id: number) => chargement((actuel) => ouvrir(id, actuel))

/** The versions, and the one asked for: by default the one in force, or the latest in use. */
const charger = (id?: number) =>
  chargement(async (actuel) => {
    if (prestataireId.value === null) return
    const lues = await fetchGrilles(prestataireId.value)
    if (!actuel()) return
    grilles.value = lues
    const enUsage = lues.filter((g) => g.etat === 'en_usage')
    const choisie = enUsage.find((g) => g.en_vigueur) ?? enUsage[0] ?? lues[0]
    await ouvrir(id ?? choisie?.id, actuel)
  })

onMounted(async () => {
  await chargement(async (actuel) => {
    const lus = await fetchPrestataires()
    if (actuel()) prestataires.value = lus
  })
  if (prestataireId.value !== null) await charger()
})
watch(prestataireId, () => {
  grilles.value = []
  grille.value = null
  vue.value = 'actes'
  void charger()
})
// Only the comparison is still to be read: going back to the acts must not reopen a version while
// another one is being opened.
watch(vue, (v) => {
  if (v === 'changements' && grille.value) void choisir(grille.value.id)
})

const peutCreer = computed(() => auth.can('social.add_grilletarifaire'))
const peutChanger = computed(
  () => grille.value?.etat === 'en_usage' && auth.can('social.change_grilletarifaire'),
)
const peutAjouterActe = computed(
  () => grille.value?.etat === 'en_usage' && auth.can('social.add_tarif'),
)
const peutCorrigerActe = computed(
  () => grille.value?.etat === 'en_usage' && auth.can('social.change_tarif'),
)

function etat(g: Grille): { texte: string; severite: string } {
  if (g.etat !== 'en_usage') return { texte: g.etat_libelle, severite: 'secondary' }
  if (g.en_vigueur) return { texte: 'En vigueur', severite: 'success' }
  // In use, not in force: over when another version followed it, or still to come.
  const passee = grilles.value.some((a) => a.en_vigueur && a.date_effet > g.date_effet)
  return passee ? { texte: 'Passée', severite: 'warn' } : { texte: 'À venir', severite: 'info' }
}
const versions = computed(() =>
  grilles.value.map((g) => ({
    id: g.id,
    label: `À partir du ${formatDate(g.date_effet)} — ${etat(g).texte}`,
  })),
)
const VUES = [
  { value: 'actes', label: 'Actes' },
  { value: 'changements', label: 'Changements' },
]

const nouvelle = ref(false)
const date = ref(false)
const annulation = ref(false)
const telechargement = ref(false)
async function excel() {
  telechargement.value = true
  try {
    telecharger(await fetchExcel(grille.value!.id))
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  } finally {
    telechargement.value = false
  }
}

async function fait(texte: string, id?: number) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  if (id) vue.value = 'actes'
  await charger(id ?? grille.value?.id)
}
</script>

<template>
  <div class="toolbar">
    <Select
      v-model="prestataireId"
      :options="prestataires"
      option-label="nom"
      option-value="id"
      filter
      placeholder="Choisir un prestataire"
      aria-label="Prestataire"
      class="search"
      data-test="tarifs-prestataire"
    />
    <Select
      v-if="versions.length"
      :model-value="grille?.id"
      :options="versions"
      option-label="label"
      option-value="id"
      aria-label="Version"
      class="version"
      data-test="tarifs-version"
      @update:model-value="choisir"
    />
    <Button
      v-if="peutCreer && prestataire"
      label="Nouvelle version"
      icon="pi pi-plus"
      class="ajouter"
      data-test="tarifs-nouvelle"
      @click="nouvelle = true"
    />
  </div>

  <Message v-if="error" severity="error" :closable="false" data-test="tarifs-erreur">
    Les tarifs n'ont pas pu être chargés : {{ error }}
  </Message>
  <p v-else-if="loading && !grille" class="sy-muted vide" data-test="tarifs-chargement">
    Chargement…
  </p>
  <p v-else-if="prestataireId === null" class="sy-muted vide" data-test="tarifs-choisir">
    Choisissez un prestataire pour voir ses tarifs.
  </p>
  <p v-else-if="!grille" class="sy-muted vide" data-test="tarifs-aucune">
    Aucune grille enregistrée pour ce prestataire.
  </p>

  <template v-if="grille && !error">
    <div class="entete" data-test="tarifs-entete">
      <div class="texte">
        <div class="titre">
          <strong>
            {{
              grille.fin
                ? `Du ${formatDate(grille.date_effet)} au ${formatDate(grille.fin)}`
                : `À partir du ${formatDate(grille.date_effet)}`
            }}
          </strong>
          <Tag :value="etat(grille).texte" :severity="etat(grille).severite" />
        </div>
        <span class="sy-muted">
          {{ grille.nombre }} acte{{ grille.nombre > 1 ? 's' : '' }}. {{ grille.origine_libelle
          }}<template v-if="grille.fichier_nom"> « {{ grille.fichier_nom }} »</template
          ><template v-if="grille.auteur">, par {{ grille.auteur }}</template
          >, le {{ formatDate(grille.date_creation.slice(0, 10)) }}.
        </span>
      </div>
      <div class="boutons-entete">
        <Button
          label="Télécharger"
          icon="pi pi-file-excel"
          severity="secondary"
          outlined
          :loading="telechargement"
          data-test="tarifs-excel"
          @click="excel"
        />
        <template v-if="peutChanger">
          <Button
            label="Corriger la date"
            icon="pi pi-calendar"
            severity="secondary"
            outlined
            data-test="tarifs-date"
            @click="date = true"
          />
          <Button
            label="Annuler la version"
            icon="pi pi-ban"
            severity="danger"
            text
            data-test="tarifs-annuler"
            @click="annulation = true"
          />
        </template>
      </div>
    </div>

    <SelectButton
      v-model="vue"
      :options="VUES"
      option-label="label"
      option-value="value"
      :allow-empty="false"
      aria-label="Afficher"
      class="vues"
      data-test="tarifs-vue"
    />
    <ActesTable
      v-if="vue === 'actes'"
      :grille="grille"
      :peut-ajouter="peutAjouterActe"
      :peut-corriger="peutCorrigerActe"
      @change="fait"
    />
    <EcartsGrille v-else-if="ecarts" :ecarts="ecarts" />

    <DateGrilleDialog v-model:visible="date" :grille="grille" @fait="fait" />
    <ConfirmerDialog
      v-model:visible="annulation"
      titre="Annuler cette version ?"
      action="Annuler la version"
      :faire="() => annulerGrille(grille!.id)"
      @fait="fait('Version annulée.')"
    >
      La version du {{ formatDate(grille.date_effet) }} ne comptera plus et la précédente, s'il y en
      a une, continuera de s'appliquer. Elle restera consultable, mais ne pourra pas être rétablie.
    </ConfirmerDialog>
  </template>
  <NouvelleGrilleDialog
    v-if="prestataire"
    v-model:visible="nouvelle"
    :prestataire="prestataire"
    :grilles="grilles"
    @fait="fait"
  />
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.version {
  min-width: 18rem;
}

.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-4);
}

.texte {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  min-width: 0;
  overflow-wrap: anywhere;
}

.titre,
.boutons-entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.vues {
  margin-bottom: var(--sy-space-4);
}

@media (max-width: 640px) {
  .version {
    flex: 1 1 100%;
    min-width: 0;
  }
}
</style>
