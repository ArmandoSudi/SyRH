<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'

import type { Prestataire } from '@/features/social/api/prestataires'
import {
  creerGrille,
  fetchExcel,
  fetchModele,
  importerGrille,
  voirFichier,
  type Apercu,
  type ErreurFichier,
  type Grille,
} from '@/features/social/api/tarifs'
import { formatDate, localDate } from '@/shared/utils/dates'
import { ApiError, telecharger, type Fichier } from '@/shared/utils/http'

import EcartsGrille from './EcartsGrille.vue'
import { useEnvoi } from './useEnvoi'

// A new version (tariff grid D22): from a file, whose changes are shown before anything is saved
// (D13, D14), from a copy of the version before, or empty.
const props = defineProps<{ prestataire: Prestataire; grilles: Grille[] }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string, id: number] }>()

type Depart = 'fichier' | 'copie' | 'vide'
const debut = ref<Date | null>(null)
const depart = ref<Depart>('fichier')
const fichier = ref<File | null>(null)
const input = ref<HTMLInputElement | null>(null)
const apercu = ref<Apercu | null>(null)
const erreurs = ref<{ nombre: number; erreurs: ErreurFichier[] } | null>(null)
const { errors, general, sending, effacer, envoyer } = useEnvoi()

const enUsage = computed(() => props.grilles.filter((g) => g.etat === 'en_usage'))
/** The version the template is filled with: the one in force, or the latest. */
const source = computed(() => enUsage.value.find((g) => g.en_vigueur) ?? enUsage.value[0])
const jour = computed(() => debut.value && localDate(debut.value))
/** The version a copy starts from. */
const copiee = computed(() => enUsage.value.find((g) => jour.value && g.date_effet < jour.value))

function oublier() {
  effacer()
  apercu.value = null
  erreurs.value = null
}
watch(visible, (ouvert) => {
  if (!ouvert) return
  debut.value = null
  depart.value = 'fichier'
  fichier.value = null
  oublier()
})
// What was shown no longer describes what would be saved.
watch([jour, depart, fichier], oublier)

function choisir(event: Event) {
  const champ = event.target as HTMLInputElement
  const choisi = champ.files?.[0]
  if (choisi) fichier.value = choisi
  champ.value = '' // the same file, corrected, can be chosen again
}

async function prendre(appel: () => Promise<Fichier>) {
  await envoyer(async () => telecharger(await appel()))
}

/** The errors of a file come as a list of their own, not as those of a form. */
async function envoyerFichier(appel: () => Promise<unknown>): Promise<boolean> {
  erreurs.value = null
  return envoyer(async () => {
    try {
      await appel()
    } catch (e) {
      const corps = e instanceof ApiError ? (e.body as { erreurs?: ErreurFichier[] } | null) : null
      if (!corps?.erreurs) throw e
      erreurs.value = corps as { nombre: number; erreurs: ErreurFichier[] }
    }
  })
}

const pret = computed(() =>
  depart.value === 'fichier' ? Boolean(jour.value && fichier.value) : Boolean(jour.value),
)

async function voir() {
  await envoyerFichier(async () => {
    apercu.value = await voirFichier(props.prestataire.id, jour.value!, fichier.value!)
  })
}

async function enregistrer() {
  let id = 0
  await envoyerFichier(async () => {
    const { id: pk } = props.prestataire
    id = (
      depart.value === 'fichier'
        ? await importerGrille(pk, jour.value!, fichier.value!, apercu.value!)
        : await creerGrille(pk, jour.value, depart.value)
    ).id
  })
  if (!id) return
  visible.value = false
  emit('fait', 'Version enregistrée.', id)
}

function valider() {
  if (!pret.value) return
  if (depart.value === 'fichier' && !apercu.value) void voir()
  else void enregistrer()
}
const libelle = computed(() => {
  if (depart.value !== 'fichier') return 'Créer la version'
  if (!apercu.value) return 'Voir les changements'
  return apercu.value.remplace ? 'Remplacer la version' : 'Enregistrer la version'
})
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Nouvelle version de la grille"
    :draggable="false"
    :style="{ width: '52rem' }"
    :breakpoints="{ '900px': '94vw' }"
    data-test="nouvelle-dialog"
  >
    <form class="form" novalidate @submit.prevent="valider">
      <p>{{ prestataire.nom }}</p>
      <div class="champ date">
        <label for="nouvelle-date">Les prix s'appliquent à partir du</label>
        <DatePicker
          v-model="debut"
          input-id="nouvelle-date"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :show-on-focus="false"
          :invalid="Boolean(errors.date_effet)"
          data-test="nouvelle-date"
        />
        <small v-for="m in errors.date_effet" :key="m" class="erreur" data-test="nouvelle-erreur">
          {{ m }}
        </small>
      </div>

      <fieldset>
        <legend>Partir</legend>
        <div class="option">
          <RadioButton v-model="depart" input-id="depart-fichier" value="fichier" />
          <label for="depart-fichier">d'un fichier Excel</label>
        </div>
        <div class="option">
          <RadioButton
            v-model="depart"
            input-id="depart-copie"
            value="copie"
            :disabled="!enUsage.length"
          />
          <label for="depart-copie">
            d'une copie de la version précédente
            <span v-if="copiee" class="sy-muted">
              (celle du {{ formatDate(copiee.date_effet) }})
            </span>
          </label>
        </div>
        <div class="option">
          <RadioButton v-model="depart" input-id="depart-vide" value="vide" />
          <label for="depart-vide">d'une grille vide, à saisir</label>
        </div>
        <small v-for="m in errors.depart" :key="m" class="erreur">{{ m }}</small>
      </fieldset>

      <template v-if="depart === 'fichier'">
        <p class="sy-muted">
          Le fichier suit le modèle de SyRH et contient toute la grille : un acte qui n'y est pas
          n'aura plus de prix.
        </p>
        <div class="ligne">
          <Button
            v-if="source"
            :label="`Modèle rempli avec la version du ${formatDate(source.date_effet)}`"
            icon="pi pi-download"
            severity="secondary"
            outlined
            size="small"
            type="button"
            data-test="modele-rempli"
            @click="prendre(() => fetchExcel(source!.id))"
          />
          <Button
            label="Modèle vide"
            icon="pi pi-download"
            severity="secondary"
            outlined
            size="small"
            type="button"
            data-test="modele-vide"
            @click="prendre(() => fetchModele(prestataire.id))"
          />
        </div>
        <div class="ligne">
          <input
            ref="input"
            type="file"
            accept=".xlsx"
            hidden
            aria-label="Fichier de la grille"
            data-test="nouvelle-fichier"
            @change="choisir"
          />
          <Button
            :label="fichier ? 'Choisir un autre fichier' : 'Choisir le fichier'"
            icon="pi pi-paperclip"
            severity="secondary"
            outlined
            type="button"
            :disabled="sending"
            @click="input?.click()"
          />
          <span v-if="fichier" class="sy-muted nom">{{ fichier.name }}</span>
        </div>
      </template>

      <Message
        v-if="general || errors.fichier"
        severity="error"
        :closable="false"
        data-test="nouvelle-refus"
      >
        {{ [general, ...(errors.fichier ?? [])].filter(Boolean).join(' ') }}
      </Message>

      <template v-if="erreurs">
        <Message severity="error" :closable="false" data-test="nouvelle-erreurs-titre">
          {{ erreurs.nombre }} erreur{{ erreurs.nombre > 1 ? 's' : '' }} à corriger dans le fichier
          : rien n'a été enregistré.
          <template v-if="erreurs.nombre > erreurs.erreurs.length">
            Les {{ erreurs.erreurs.length }} premières sont affichées.
          </template>
        </Message>
        <DataTable
          :value="erreurs.erreurs"
          size="small"
          scrollable
          scroll-height="18rem"
          data-test="nouvelle-erreurs"
        >
          <Column field="ligne" header="Ligne" class="sy-num" />
          <Column field="colonne" header="Colonne" />
          <Column field="message" header="Erreur" />
        </DataTable>
      </template>

      <template v-if="apercu">
        <Message
          v-if="apercu.remplace"
          severity="warn"
          :closable="false"
          data-test="nouvelle-remplace"
        >
          Une version commence déjà le {{ formatDate(jour) }}. L'enregistrement la remplacera : elle
          restera consultable, mais ne comptera plus.
        </Message>
        <p data-test="nouvelle-nombre">
          Le fichier contient {{ apercu.nombre }} acte{{ apercu.nombre > 1 ? 's' : '' }}. Rien n'est
          encore enregistré.
        </p>
        <EcartsGrille :ecarts="apercu" />
      </template>

      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          :label="libelle"
          type="submit"
          :disabled="!pret"
          :loading="sending"
          data-test="nouvelle-valider"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="./form.css"></style>
<style scoped>
.date {
  max-width: 20rem;
}

fieldset {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  margin-bottom: var(--sy-space-2);
  padding: 0;
}

.option,
.ligne {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
}

.ligne {
  flex-wrap: wrap;
}

.nom {
  overflow-wrap: anywhere;
}
</style>
