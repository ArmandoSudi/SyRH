<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  GENRES_BAREME,
  fetchBaremes,
  pourcent,
  resume,
  usd,
  type Bareme,
  type GenreBareme,
} from '@/features/paie/api/baremes'
import { fetchRubriques, type RubriquePaie } from '@/features/paie/api/rubriques'
import BaremeDialog from '@/features/paie/components/BaremeDialog.vue'
import { formatDate, localDate } from '@/shared/utils/dates'

// The items that take a scale, with their version in force today; one item's versions and
// values below. Rémunération and its chef add and correct versions (pay scales D10, D11).
const auth = useAuthStore()
const toast = useToast()
const peutAjouter = computed(() => auth.can('paie.add_bareme'))
const peutCorriger = computed(() => auth.can('paie.change_bareme'))

const rubriques = ref<RubriquePaie[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

const choisie = ref<RubriquePaie | null>(null)
const versions = ref<Bareme[]>([])
const version = ref<Bareme | null>(null)
const chargeVersions = ref(false)

const dialogue = ref(false)
const corrigee = ref<Bareme | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const rows = await fetchRubriques({ date: localDate(new Date()) })
    rubriques.value = rows.filter((r) => r.genre_bareme !== '')
    if (choisie.value) {
      choisie.value = rubriques.value.find((r) => r.id === choisie.value!.id) ?? null
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    rubriques.value = []
  } finally {
    loading.value = false
  }
}

async function choisir(rubrique: RubriquePaie, versionId?: number) {
  choisie.value = rubrique
  chargeVersions.value = true
  try {
    versions.value = await fetchBaremes(rubrique.id)
    const enVigueur = rubrique.bareme_en_vigueur?.id
    version.value =
      versions.value.find((v) => v.id === (versionId ?? enVigueur)) ?? versions.value[0] ?? null
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    versions.value = []
    version.value = null
  } finally {
    chargeVersions.value = false
  }
}

function nouvelle() {
  corrigee.value = null
  dialogue.value = true
}

function corriger(v: Bareme) {
  corrigee.value = v
  dialogue.value = true
}

async function enregistre(saved: Bareme) {
  toast.add({ severity: 'success', summary: 'Barème enregistré.', life: 3000 })
  await load()
  if (choisie.value) await choisir(choisie.value, saved.id)
}

const genre = computed(() => (choisie.value?.genre_bareme || 'taux') as GenreBareme)

onMounted(load)
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="baremes-error">
    Les barèmes n'ont pas pu être chargés : {{ error }}
  </Message>

  <DataTable
    :value="rubriques"
    :loading="loading"
    data-key="id"
    class="baremes"
    :row-class="(r: RubriquePaie) => (r.id === choisie?.id ? 'choisie' : '')"
    data-test="baremes"
  >
    <template #empty>
      <p class="sy-muted empty">Aucune rubrique ne prend de barème.</p>
    </template>
    <Column header="Rubrique">
      <template #body="{ data }">
        <div>
          <span class="sy-num">{{ data.code }}</span> — {{ data.libelle }}
        </div>
      </template>
    </Column>
    <Column header="Barème">
      <template #body="{ data }">
        <span class="nowrap">{{ GENRES_BAREME[data.genre_bareme as GenreBareme] }}</span>
      </template>
    </Column>
    <Column header="En vigueur">
      <template #body="{ data }">
        <template v-if="data.bareme_en_vigueur">
          <div data-test="resume">{{ resume(data.genre_bareme, data.bareme_en_vigueur) }}</div>
          <div class="sy-muted petit">
            depuis le {{ formatDate(data.bareme_en_vigueur.date_effet) }}
          </div>
        </template>
        <Tag v-else value="À renseigner" severity="warn" data-test="a-renseigner" />
      </template>
    </Column>
    <Column class="actions-col">
      <template #body="{ data }">
        <Button
          label="Voir"
          icon="pi pi-angle-right"
          icon-pos="right"
          text
          size="small"
          :aria-label="`Voir le barème de ${data.code}`"
          data-test="bareme-voir"
          @click="choisir(data)"
        />
      </template>
    </Column>
  </DataTable>

  <section v-if="choisie" class="detail" data-test="bareme-detail">
    <div class="detail-entete">
      <h3>{{ choisie.code }} — {{ choisie.libelle }}</h3>
      <Button
        v-if="peutAjouter"
        label="Nouvelle version"
        icon="pi pi-plus"
        data-test="bareme-nouvelle"
        @click="nouvelle"
      />
    </div>

    <div class="colonnes">
      <DataTable
        :value="versions"
        :loading="chargeVersions"
        data-key="id"
        class="versions"
        :row-class="(v: Bareme) => (v.id === version?.id ? 'choisie' : '')"
        data-test="bareme-versions"
      >
        <template #empty>
          <p class="sy-muted empty">Aucune version : la rubrique n'a pas encore de valeur.</p>
        </template>
        <Column header="Date d'effet">
          <template #body="{ data }">
            <button type="button" class="lien sy-num" data-test="version" @click="version = data">
              {{ formatDate(data.date_effet) }}
            </button>
            <Tag
              v-if="data.id === choisie.bareme_en_vigueur?.id"
              value="En vigueur"
              severity="success"
              class="en-vigueur"
            />
          </template>
        </Column>
        <Column header="Valeurs">
          <template #body="{ data }">{{ resume(genre, data) }}</template>
        </Column>
        <Column v-if="peutCorriger" class="actions-col">
          <template #body="{ data }">
            <span
              v-if="data.correction_refusee"
              class="sy-muted petit"
              :title="data.correction_refusee"
              data-test="version-verrouillee"
              >Verrouillée</span
            >
            <Button
              v-else
              icon="pi pi-pencil"
              text
              severity="secondary"
              :aria-label="`Corriger la version du ${formatDate(data.date_effet)}`"
              data-test="version-corriger"
              @click="corriger(data)"
            />
          </template>
        </Column>
      </DataTable>

      <div v-if="version" class="valeurs" data-test="bareme-valeurs">
        <h4>Au {{ formatDate(version.date_effet) }}</h4>
        <p v-if="genre === 'taux'" class="grand">{{ pourcent(version.taux ?? 0) }}</p>
        <dl v-else-if="genre === 'allocations'">
          <dt>Par enfant à charge</dt>
          <dd class="sy-num">{{ usd(version.montant_enfant ?? 0) }}</dd>
          <dt>Pour l’épouse</dt>
          <dd class="sy-num">{{ usd(version.montant_epouse ?? 0) }}</dd>
        </dl>
        <table v-else-if="genre === 'par_grade'" class="lignes">
          <tbody>
            <tr v-for="m in version.montants" :key="m.grade">
              <th scope="row">
                <span class="sy-num">{{ m.grade_code }}</span>
                <span class="sy-muted petit nom-grade">{{ m.grade_nom }}</span>
              </th>
              <td class="sy-num montant">{{ usd(m.montant) }}</td>
            </tr>
          </tbody>
        </table>
        <table v-else class="lignes">
          <tbody>
            <tr v-for="(t, i) in version.tranches" :key="i">
              <th scope="row">
                {{
                  t.plafond === null
                    ? `Au-delà de ${usd(version.tranches[i - 1]?.plafond ?? 0)}`
                    : `Jusqu’à ${usd(t.plafond)}`
                }}
              </th>
              <td class="sy-num montant">{{ pourcent(t.taux) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <BaremeDialog
    v-if="choisie"
    v-model:visible="dialogue"
    :rubrique="choisie"
    :version="corrigee"
    :depart="choisie.bareme_en_vigueur"
    @enregistre="enregistre"
  />
</template>

<style scoped>
.baremes :deep(.p-datatable-table-container),
.versions :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

:deep(tr.choisie) {
  background: var(--p-highlight-background, var(--sy-surface-2, rgba(0, 0, 0, 0.04)));
}

.actions-col {
  width: 6rem;
  text-align: right;
}

.petit {
  font-size: 0.85rem;
}

.nowrap {
  white-space: nowrap;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.detail {
  margin-top: var(--sy-space-5, 2rem);
}

.detail-entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-3);
}

.detail-entete h3 {
  margin: 0;
  font-size: 1rem;
}

.colonnes {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  gap: var(--sy-space-4);
  align-items: start;
}

.lien {
  border: 0;
  background: none;
  padding: 0;
  color: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.en-vigueur {
  margin-left: var(--sy-space-2);
}

.valeurs h4 {
  margin: 0 0 var(--sy-space-2);
  font-size: 0.9rem;
}

.grand {
  font-size: 1.5rem;
  margin: 0;
}

.lignes {
  width: 100%;
  border-collapse: collapse;
}

.lignes th,
.lignes td {
  padding: var(--sy-space-1) 0;
  border-bottom: 1px solid var(--sy-border, rgba(0, 0, 0, 0.08));
  text-align: left;
  font-weight: normal;
}

.nom-grade {
  margin-left: var(--sy-space-2);
}

.lignes .montant {
  text-align: right;
  white-space: nowrap;
}

dl {
  display: grid;
  grid-template-columns: auto auto;
  gap: var(--sy-space-1) var(--sy-space-3);
  margin: 0;
}

dd {
  margin: 0;
  text-align: right;
}

@media (max-width: 900px) {
  .colonnes {
    grid-template-columns: 1fr;
  }
}
</style>
