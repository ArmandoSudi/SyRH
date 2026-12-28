<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'

import {
  complet,
  exporterListe,
  fetchApercu,
  fetchListes,
  fetchSources,
  retirerListe,
  type Apercu,
  type Definition,
  type Filtre,
  type ListeEnregistree,
  type Quand,
  type Source,
  type Standard,
  type Tri,
} from '@/features/listes/api/listes'
import EnregistrerDialog from '@/features/listes/components/EnregistrerDialog.vue'
import FiltreLigne from '@/features/listes/components/FiltreLigne.vue'
import { messagesErreur } from '@/features/validations/components/statuts'
import { localDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

/** « Listes »: any list of the staff, saved and exported (specs/2026-12-28-list-builder). */
const toast = useToast()
const sources = ref<Source[]>([])
const standards = ref<Standard[]>([])
const listes = ref<ListeEnregistree[]>([])
const panne = ref<string | null>(null)

// The list on screen.
const depart = ref<string | null>(null)
const cle = ref('')
const colonnes = ref<string[]>([])
/** Each with its own key, so that taking one out does not mix the others. */
const filtres = ref<{ id: number; filtre: Filtre }[]>([])
const tris = ref<Tri[]>([])
const aujourdhui = new Date()
const jour = ref<Date | null>(aujourdhui)
const du = ref<Date | null>(new Date(aujourdhui.getFullYear(), 0, 1))
const au = ref<Date | null>(aujourdhui)

const source = computed(() => sources.value.find((s) => s.cle === cle.value) ?? null)
const libelles = computed(
  () => new Map(source.value?.colonnes.map((c) => [c.cle, c.libelle] as const)),
)
const quand = computed<Quand>(() => ({
  jour: localDate(jour.value ?? aujourdhui),
  du: localDate(du.value ?? aujourdhui),
  au: localDate(au.value ?? aujourdhui),
}))
const definition = computed<Definition>(() => ({
  source: cle.value,
  colonnes: colonnes.value,
  filtres: filtres.value.map((f) => f.filtre).filter(complet),
  tris: tris.value.filter((t) => t.colonne),
}))
const enregistree = computed(
  () => listes.value.find((l) => `liste-${l.id}` === depart.value) ?? null,
)
const mienne = computed(() => (enregistree.value?.mienne ? enregistree.value : null))
const titre = computed(
  () =>
    enregistree.value?.nom ??
    standards.value.find((s) => s.cle === depart.value)?.nom ??
    source.value?.libelle ??
    'Liste',
)
const departs = computed(() => {
  const options = (rows: ListeEnregistree[], auteur = false) =>
    rows.map((l) => ({
      value: `liste-${l.id}`,
      label: auteur && l.auteur ? `${l.nom} (${l.auteur})` : l.nom,
    }))
  return [
    { groupe: 'Mes listes', options: options(listes.value.filter((l) => l.mienne)) },
    {
      groupe: 'Listes partagées',
      options: options(
        listes.value.filter((l) => !l.mienne),
        true,
      ),
    },
    {
      groupe: 'Listes de SyRH',
      options: standards.value.map((s) => ({ value: s.cle, label: s.nom })),
    },
  ].filter((g) => g.options.length)
})

let numero = 0
function poser(d: Definition) {
  cle.value = d.source
  colonnes.value = [...d.colonnes]
  filtres.value = d.filtres.map((filtre) => ({ id: ++numero, filtre: { ...filtre } }))
  tris.value = d.tris.map((t) => ({ ...t }))
}
function ouvrir(valeur: string) {
  depart.value = valeur
  const choisie =
    listes.value.find((l) => `liste-${l.id}` === valeur) ??
    standards.value.find((s) => s.cle === valeur)
  if (choisie) poser(choisie.definition)
}
function changerSource(valeur: string) {
  depart.value = null
  const premieres = sources.value.find((s) => s.cle === valeur)?.colonnes.slice(0, 6) ?? []
  poser({ source: valeur, colonnes: premieres.map((c) => c.cle), filtres: [], tris: [] })
}
function deplacer(rang: number, pas: -1 | 1) {
  const suite = [...colonnes.value]
  const [prise] = suite.splice(rang, 1)
  suite.splice(rang + pas, 0, prise!)
  colonnes.value = suite
}

onMounted(async () => {
  try {
    const [lues, enregistrees] = await Promise.all([fetchSources(), fetchListes()])
    sources.value = lues.sources
    standards.value = lues.standards
    listes.value = enregistrees
    ouvrir(lues.standards[0]!.cle)
  } catch (e) {
    panne.value = messagesErreur(e).join(' ')
  }
})

// The first rows, read again a moment after the last change.
const apercu = ref<Apercu | null>(null)
const erreur = ref<string | null>(null)
const lecture = ref(false)
let dernier = 0
let attente: ReturnType<typeof setTimeout> | undefined
watch(
  () => JSON.stringify([definition.value, quand.value]),
  () => {
    clearTimeout(attente)
    const appel = ++dernier
    erreur.value = null
    if (!colonnes.value.length) {
      apercu.value = null
      lecture.value = false
      return
    }
    lecture.value = true
    attente = setTimeout(async () => {
      try {
        const lu = await fetchApercu(definition.value, quand.value)
        if (appel === dernier) apercu.value = lu
      } catch (e) {
        if (appel === dernier) {
          apercu.value = null
          erreur.value = messagesErreur(e).join(' ')
        }
      } finally {
        if (appel === dernier) lecture.value = false
      }
    }, 300)
  },
)

const exporte = ref<'excel' | 'pdf' | null>(null)
async function exporter(format: 'excel' | 'pdf') {
  exporte.value = format
  try {
    telecharger(await exporterListe(format, titre.value, definition.value, quand.value))
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  } finally {
    exporte.value = null
  }
}

const dialogue = ref(false)
async function gardee(liste: ListeEnregistree) {
  toast.add({ severity: 'success', summary: 'Liste enregistrée.', life: 4000 })
  listes.value = [...listes.value.filter((l) => l.id !== liste.id), liste].sort((a, b) =>
    a.nom.localeCompare(b.nom),
  )
  depart.value = `liste-${liste.id}`
}
async function retirer(liste: ListeEnregistree) {
  try {
    await retirerListe(liste.id)
    listes.value = listes.value.filter((l) => l.id !== liste.id)
    depart.value = null
    toast.add({ severity: 'success', summary: 'Liste retirée.', life: 4000 })
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  }
}
</script>

<template>
  <Message v-if="panne" severity="error" :closable="false" data-test="listes-panne">
    Les listes n'ont pas pu être chargées : {{ panne }}
  </Message>
  <template v-else-if="source">
    <section class="sy-card reglages">
      <div class="rangee">
        <div class="champ">
          <label for="liste-depart">Liste</label>
          <Select
            :model-value="depart"
            label-id="liste-depart"
            :options="departs"
            option-group-label="groupe"
            option-group-children="options"
            option-label="label"
            option-value="value"
            placeholder="Nouvelle liste"
            data-test="liste-depart"
            @update:model-value="ouvrir"
          />
        </div>
        <div class="champ">
          <label for="liste-source">Ce que la liste montre</label>
          <Select
            :model-value="cle"
            label-id="liste-source"
            :options="sources"
            option-label="libelle"
            option-value="cle"
            data-test="liste-source"
            @update:model-value="changerSource"
          />
        </div>
        <template v-if="source.periode">
          <div class="champ date">
            <label for="liste-du">Du</label>
            <DatePicker v-model="du" input-id="liste-du" date-format="dd/mm/yy" show-icon />
          </div>
          <div class="champ date">
            <label for="liste-au">Au</label>
            <DatePicker v-model="au" input-id="liste-au" date-format="dd/mm/yy" show-icon />
          </div>
        </template>
        <div v-else class="champ date">
          <label for="liste-jour">Situation au</label>
          <DatePicker v-model="jour" input-id="liste-jour" date-format="dd/mm/yy" show-icon />
        </div>
      </div>

      <div class="champ">
        <label for="liste-colonnes">Colonnes</label>
        <MultiSelect
          v-model="colonnes"
          label-id="liste-colonnes"
          :options="source.colonnes"
          option-label="libelle"
          option-value="cle"
          filter
          :show-toggle-all="false"
          :max-selected-labels="0"
          selected-items-label="{0} colonnes choisies"
          placeholder="Choisir les colonnes"
          class="choix-colonnes"
          data-test="liste-colonnes"
        />
        <ol v-if="colonnes.length" class="ordre" aria-label="Ordre des colonnes">
          <li v-for="(c, rang) in colonnes" :key="c" data-test="colonne">
            <Button
              icon="pi pi-angle-left"
              severity="secondary"
              text
              size="small"
              :disabled="rang === 0"
              :aria-label="`Avancer ${libelles.get(c)}`"
              @click="deplacer(rang, -1)"
            />
            {{ libelles.get(c) }}
            <Button
              icon="pi pi-angle-right"
              severity="secondary"
              text
              size="small"
              :disabled="rang === colonnes.length - 1"
              :aria-label="`Reculer ${libelles.get(c)}`"
              data-test="colonne-reculer"
              @click="deplacer(rang, 1)"
            />
          </li>
        </ol>
      </div>

      <div class="champ">
        <span class="titre">Filtres</span>
        <FiltreLigne
          v-for="(f, rang) in filtres"
          :key="f.id"
          v-model="f.filtre"
          :source="source"
          :quand="quand"
          @retirer="filtres.splice(rang, 1)"
        />
        <Button
          v-if="filtres.length < 10"
          label="Ajouter un filtre"
          icon="pi pi-plus"
          severity="secondary"
          text
          size="small"
          class="ajout"
          data-test="filtre-ajouter"
          @click="
            filtres.push({
              id: ++numero,
              filtre: { colonne: '', operateur: 'contient', valeur: '' },
            })
          "
        />
      </div>

      <div class="champ">
        <span class="titre">Tris</span>
        <div v-for="(t, rang) in tris" :key="rang" class="tri" data-test="tri">
          <span class="sy-muted">{{ rang ? 'puis par' : 'Par' }}</span>
          <Select
            v-model="t.colonne"
            :options="source.colonnes"
            option-label="libelle"
            option-value="cle"
            filter
            placeholder="Colonne"
            aria-label="Colonne du tri"
            class="tri-colonne"
          />
          <Button
            :label="t.decroissant ? 'Décroissant' : 'Croissant'"
            :icon="t.decroissant ? 'pi pi-sort-amount-down' : 'pi pi-sort-amount-up-alt'"
            severity="secondary"
            text
            size="small"
            @click="t.decroissant = !t.decroissant"
          />
          <Button
            icon="pi pi-times"
            severity="secondary"
            text
            rounded
            aria-label="Retirer ce tri"
            @click="tris.splice(rang, 1)"
          />
        </div>
        <Button
          v-if="tris.length < 3"
          label="Ajouter un tri"
          icon="pi pi-plus"
          severity="secondary"
          text
          size="small"
          class="ajout"
          data-test="tri-ajouter"
          @click="tris.push({ colonne: '', decroissant: false })"
        />
      </div>
    </section>

    <section class="sy-card resultat">
      <div class="toolbar">
        <h2 class="sy-card-title nom">
          {{ titre }}
          <span v-if="apercu" class="sy-muted total" data-test="liste-total">
            {{ apercu.total }} ligne{{ apercu.total > 1 ? 's' : '' }}
          </span>
        </h2>
        <span class="gestes">
          <Button
            v-if="mienne"
            label="Retirer"
            severity="secondary"
            text
            data-test="liste-retirer"
            @click="retirer(mienne)"
          />
          <Button
            label="Enregistrer"
            icon="pi pi-save"
            severity="secondary"
            outlined
            :disabled="!apercu"
            data-test="liste-enregistrer"
            @click="dialogue = true"
          />
          <Button
            label="PDF"
            icon="pi pi-file-pdf"
            severity="secondary"
            outlined
            :disabled="!apercu || lecture"
            :loading="exporte === 'pdf'"
            data-test="liste-pdf"
            @click="exporter('pdf')"
          />
          <Button
            label="Excel"
            icon="pi pi-file-excel"
            :disabled="!apercu || lecture"
            :loading="exporte === 'excel'"
            data-test="liste-excel"
            @click="exporter('excel')"
          />
        </span>
      </div>
      <Message v-if="erreur" severity="error" :closable="false" data-test="liste-erreur">
        {{ erreur }}
      </Message>
      <p v-else-if="!colonnes.length" class="sy-muted">Choisissez au moins une colonne.</p>
      <p v-else-if="!apercu" class="sy-muted">Chargement…</p>
      <p v-else-if="!apercu.total" class="sy-muted" data-test="liste-vide">Aucune ligne.</p>
      <template v-else>
        <div
          class="cadre"
          tabindex="0"
          role="region"
          :aria-label="titre"
          :aria-busy="lecture"
          :class="{ relecture: lecture }"
        >
          <table data-test="liste-apercu">
            <thead>
              <tr>
                <th
                  v-for="c in apercu.colonnes"
                  :key="c.cle"
                  scope="col"
                  :class="{ nombre: c.nature === 'nombre' }"
                >
                  {{ c.libelle }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(ligne, rang) in apercu.lignes" :key="rang">
                <td
                  v-for="(valeur, n) in ligne"
                  :key="n"
                  :class="{ nombre: apercu.colonnes[n]?.nature === 'nombre' }"
                >
                  {{ valeur || '—' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="apercu.total > apercu.lignes.length" class="sy-muted reste">
          Les {{ apercu.lignes.length }} premières lignes. Les fichiers les ont toutes.
        </p>
      </template>
    </section>
    <EnregistrerDialog
      v-model:visible="dialogue"
      :definition="definition"
      :liste="mienne"
      :nom="depart ? titre : ''"
      @fait="gardee"
    />
  </template>
  <p v-else class="sy-muted">Chargement…</p>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.reglages {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
  margin-bottom: var(--sy-space-4);
}

.rangee {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3);
}

.rangee > .champ {
  flex: 1 1 15rem;
}

.rangee > .date {
  flex: 0 1 11rem;
}

.titre {
  font-weight: 500;
}

.choix-colonnes {
  max-width: 24rem;
}

.ordre {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin: var(--sy-space-1) 0 0;
  padding: 0;
  list-style: none;
}

.ordre li {
  display: inline-flex;
  align-items: center;
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-md);
  font-size: 0.9rem;
}

.ordre :deep(.p-button) {
  padding: var(--sy-space-1);
}

.tri {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.tri-colonne {
  flex: 0 1 16rem;
  min-width: 0;
}

.ajout {
  align-self: flex-start;
}

.nom {
  margin: 0;
}

.total {
  margin-left: var(--sy-space-2);
  font-size: 0.9rem;
  font-weight: 400;
}

.gestes {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin-left: auto;
}

.resultat {
  min-width: 0;
}

.cadre {
  max-height: 36rem;
  overflow: auto;
}

.relecture {
  opacity: 0.6;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}

th {
  position: sticky;
  top: 0;
  background: var(--sy-surface);
  text-align: left;
  white-space: nowrap;
}

th,
td {
  padding: var(--sy-space-2) var(--sy-space-3);
  border-bottom: 1px solid var(--sy-border);
  vertical-align: top;
}

.nombre {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.reste {
  margin: var(--sy-space-3) 0 0;
}
</style>
