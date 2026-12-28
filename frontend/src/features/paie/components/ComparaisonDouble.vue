<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'
import { useToast } from 'primevue/usetoast'

import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { montant, signe } from '@/features/paie/api/calcul'
import {
  fetchDoubleFichier,
  type Comparaison,
  type EcartDouble,
  type FiltresDouble,
} from '@/features/paie/api/double'
import ExplicationDoubleDialog, {
  type EcartChoisi,
} from '@/features/paie/components/ExplicationDoubleDialog.vue'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, localDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

// A month of the parallel run compared: the totals, the items that differ, then a row per
// difference, explained one by one or together (parallel run D10 to D16).
interface Ligne extends EcartChoisi {
  cle: string
  unite_nom: string
  unites: number[]
}
const props = defineProps<{ comparaison: Comparaison; modifiable: boolean; loading: boolean }>()
const emit = defineEmits<{ change: [] }>()
const toast = useToast()

const unites = ref<NoeudUnite[]>([])
const unite = ref<number | null>(null)
const poste = ref<string | null>(null)
const etat = ref<FiltresDouble['etat']>(null)
const choisies = ref<Ligne[]>([])
const ouverts = ref<EcartChoisi[]>([])

onMounted(async () => {
  try {
    unites.value = arbreUnites(await fetchUnites())
  } catch {
    unites.value = [] // the filter only
  }
})

const uniteSelection = computed({
  get: () => (unite.value ? { [String(unite.value)]: true } : null),
  set: (selection: Record<string, boolean> | null) => {
    const key = selection && Object.keys(selection)[0]
    unite.value = key ? Number(key) : null
    choisies.value = []
  },
})

/** An agent absent from one side counts apart from one absent from the other, as in the totals. */
const posteDuTotal = (e: EcartDouble) =>
  e.poste === ':presence' ? `:presence:${e.officiel === null ? 'officiel' : 'syrh'}` : e.poste
const aExpliquer = (e: EcartDouble) => !e.explication?.valable

const lignes = computed<Ligne[]>(() =>
  props.comparaison.agents.flatMap((a) =>
    a.ecarts.map((ecart) => ({
      cle: `${a.agent}|${ecart.poste}`,
      agent: a.agent,
      matricule: a.matricule,
      agent_nom: a.agent_nom,
      unite_nom: a.unite_nom,
      unites: a.unites,
      ecart,
    })),
  ),
)
const visibles = computed(() =>
  lignes.value.filter(
    (li) =>
      (!unite.value || li.unites.includes(unite.value)) &&
      (!poste.value || posteDuTotal(li.ecart) === poste.value) &&
      (!etat.value || aExpliquer(li.ecart) === (etat.value === 'a_expliquer')),
  ),
)
const ETATS = [
  { value: 'a_expliquer', label: 'À expliquer' },
  { value: 'expliques', label: 'Expliqués' },
]

const totaux = computed(() => {
  const { officiel, syrh, ecart } = props.comparaison.totaux
  const agents = officiel.agents - syrh.agents
  return [
    {
      libelle: 'Agents payés',
      officiel: String(officiel.agents),
      syrh: String(syrh.agents),
      ecart: `${agents > 0 ? '+' : ''}${agents}`.replace('-', '−'),
    },
    {
      libelle: 'Net à payer (USD)',
      officiel: montant(officiel.net),
      syrh: montant(syrh.net),
      ecart: signe(ecart),
    },
  ]
})

function choisirPoste(valeur: string) {
  poste.value = poste.value === valeur ? null : valeur
  choisies.value = []
}

function explique(texte: string) {
  ouverts.value = []
  choisies.value = []
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  emit('change')
}

const ouAbsent = (valeur: string | null) => (valeur === null ? 'absent' : montant(valeur))
const jour = (iso: string) => formatDate(localDate(new Date(iso)))
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`

// The files, with the rows on screen.
const enCours = ref<'pdf' | 'excel' | null>(null)
const refus = ref<string | null>(null)
async function exporter(format: 'pdf' | 'excel') {
  if (enCours.value) return
  enCours.value = format
  refus.value = null
  try {
    const filtres = { unite: unite.value, poste: poste.value, etat: etat.value }
    telecharger(await fetchDoubleFichier(format, props.comparaison.mois, filtres))
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    enCours.value = null
  }
}
</script>

<template>
  <div class="comparaison" data-test="comparaison">
    <Message v-if="!comparaison.enregistre" severity="info" :closable="false">
      Côté SyRH, c'est la simulation du jour : elle suit les dossiers et les barèmes jusqu'à la
      soumission de la clôture.
    </Message>
    <Message
      v-if="comparaison.a_expliquer"
      severity="warn"
      :closable="false"
      data-test="comparaison-etat"
    >
      <strong>{{ pluriel(comparaison.a_expliquer, 'écart') }} à expliquer</strong>, sur
      {{ comparaison.ecarts }}, pour {{ pluriel(comparaison.compares, 'agent') }} comparés.
    </Message>
    <Message v-else severity="success" :closable="false" data-test="comparaison-etat">
      {{
        comparaison.ecarts
          ? `Les ${comparaison.ecarts} écarts sont expliqués.`
          : `Aucun écart : les deux paies sont identiques pour ${pluriel(comparaison.compares, 'agent')}.`
      }}
    </Message>
    <Message
      v-if="comparaison.incomplets.length"
      severity="warn"
      :closable="false"
      data-test="comparaison-incomplets"
    >
      À compléter dans SyRH, non comparés :
      {{ comparaison.incomplets.map((i) => `${i.agent_nom} (${i.matricule})`).join(', ') }}.
    </Message>

    <div class="syntheses">
      <table class="synthese" data-test="comparaison-totaux">
        <thead>
          <tr>
            <th scope="col">Totaux</th>
            <th scope="col" class="droite">Officielle</th>
            <th scope="col" class="droite">SyRH</th>
            <th scope="col" class="droite">Écart</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in totaux" :key="t.libelle">
            <th scope="row">{{ t.libelle }}</th>
            <td class="droite sy-num">{{ t.officiel }}</td>
            <td class="droite sy-num">{{ t.syrh }}</td>
            <td class="droite sy-num">{{ t.ecart }}</td>
          </tr>
        </tbody>
      </table>
      <table v-if="comparaison.postes.length" class="synthese" data-test="comparaison-postes">
        <thead>
          <tr>
            <th scope="col">Par rubrique</th>
            <th scope="col" class="droite">Agents</th>
            <th scope="col" class="droite">À expliquer</th>
            <th scope="col" class="droite">Effet sur le net</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in comparaison.postes" :key="p.poste">
            <th scope="row">
              <button
                type="button"
                class="lien"
                :aria-pressed="poste === p.poste"
                data-test="comparaison-poste"
                @click="choisirPoste(p.poste)"
              >
                {{ p.libelle }}
              </button>
            </th>
            <td class="droite sy-num">{{ p.agents }}</td>
            <td class="droite sy-num">{{ p.a_expliquer }}</td>
            <td class="droite sy-num">{{ signe(p.effet) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <template v-if="comparaison.ecarts">
      <div class="toolbar" role="search" aria-label="Filtrer les écarts">
        <label class="field">
          <span class="sy-muted">Service</span>
          <TreeSelect
            v-model="uniteSelection"
            :options="unites"
            selection-mode="single"
            placeholder="Tous"
            aria-label="Service"
            show-clear
            filter
            class="filtre"
            data-test="comparaison-unite"
          />
        </label>
        <label class="field">
          <span class="sy-muted">Rubrique</span>
          <Select
            v-model="poste"
            :options="comparaison.postes"
            option-label="libelle"
            option-value="poste"
            placeholder="Toutes"
            aria-label="Rubrique"
            show-clear
            class="filtre"
            data-test="comparaison-rubrique"
            @update:model-value="choisies = []"
          />
        </label>
        <label class="field">
          <span class="sy-muted">État</span>
          <Select
            v-model="etat"
            :options="ETATS"
            option-label="label"
            option-value="value"
            placeholder="Tous"
            aria-label="État"
            show-clear
            class="filtre"
            data-test="comparaison-filtre-etat"
            @update:model-value="choisies = []"
          />
        </label>
        <div class="fichiers">
          <Button
            label="PDF"
            icon="pi pi-file-pdf"
            severity="secondary"
            outlined
            size="small"
            aria-label="Télécharger la comparaison en PDF"
            :loading="enCours === 'pdf'"
            data-test="comparaison-pdf"
            @click="exporter('pdf')"
          />
          <Button
            label="Excel"
            icon="pi pi-file-excel"
            severity="secondary"
            outlined
            size="small"
            aria-label="Télécharger la comparaison en Excel"
            :loading="enCours === 'excel'"
            data-test="comparaison-excel"
            @click="exporter('excel')"
          />
        </div>
      </div>
      <small v-if="refus" class="erreur" role="alert" data-test="comparaison-refus">{{
        refus
      }}</small>
      <div v-if="modifiable" class="ensemble">
        <Button
          :label="choisies.length ? `Expliquer ${pluriel(choisies.length, 'écart')}` : 'Expliquer'"
          icon="pi pi-pencil"
          size="small"
          :disabled="!choisies.length"
          data-test="comparaison-expliquer-ensemble"
          @click="ouverts = [...choisies]"
        />
        <span class="sy-muted petit">
          Cochez les écarts qui ont la même explication ; la case du titre coche tous ceux des
          filtres.
        </span>
      </div>

      <DataTable
        v-model:selection="choisies"
        :value="visibles"
        :loading="loading"
        data-key="cle"
        paginator
        :rows="25"
        :always-show-paginator="false"
        class="ecarts"
        data-test="comparaison-ecarts"
      >
        <template #empty>
          <p class="sy-muted empty">Aucun écart ne correspond à ces filtres.</p>
        </template>
        <Column v-if="modifiable" selection-mode="multiple" class="cocher" />
        <Column header="Agent">
          <template #body="{ data }">
            <div>{{ data.agent_nom }}</div>
            <div class="sy-muted petit">
              <span class="sy-num">{{ data.matricule }}</span
              ><template v-if="data.unite_nom">, {{ data.unite_nom }}</template>
            </div>
            <div class="etroit petit" data-test="comparaison-etroit">
              {{ data.ecart.libelle }} : officielle
              <span class="sy-num">{{ ouAbsent(data.ecart.officiel) }}</span
              >, SyRH <span class="sy-num">{{ ouAbsent(data.ecart.syrh) }}</span>
            </div>
          </template>
        </Column>
        <Column header="Rubrique" header-class="large" body-class="large">
          <template #body="{ data }">{{ data.ecart.libelle }}</template>
        </Column>
        <Column header="Officielle" header-class="large droite" body-class="large droite">
          <template #body="{ data }">
            <span class="sy-num">{{ ouAbsent(data.ecart.officiel) }}</span>
          </template>
        </Column>
        <Column header="SyRH" header-class="large droite" body-class="large droite">
          <template #body="{ data }">
            <span class="sy-num">{{ ouAbsent(data.ecart.syrh) }}</span>
          </template>
        </Column>
        <Column header="Écart" class="droite">
          <template #body="{ data }">
            <strong class="sy-num" data-test="comparaison-ecart">{{
              signe(data.ecart.ecart)
            }}</strong>
          </template>
        </Column>
        <Column header="Explication" class="explication-col">
          <template #body="{ data }">
            <Tag v-if="!data.ecart.explication" value="À expliquer" severity="danger" />
            <template v-else>
              <Tag
                :value="data.ecart.explication.cause_libelle"
                :severity="data.ecart.explication.valable ? 'secondary' : 'danger'"
              />
              <p class="motif" data-test="comparaison-explication">
                « {{ data.ecart.explication.motif }} »
                <span class="sy-muted petit">
                  <template v-if="data.ecart.explication.auteur"
                    >{{ data.ecart.explication.auteur }}, </template
                  >le {{ jour(data.ecart.explication.le) }}
                </span>
                <span v-if="!data.ecart.explication.valable" class="erreur petit">
                  Un montant a changé depuis : à expliquer à nouveau.
                </span>
              </p>
            </template>
            <Button
              v-if="modifiable"
              :label="data.ecart.explication ? 'Corriger' : 'Expliquer'"
              icon="pi pi-pencil"
              size="small"
              severity="secondary"
              text
              :aria-label="`Expliquer l'écart de ${data.agent_nom}, ${data.ecart.libelle}`"
              data-test="comparaison-expliquer"
              @click="ouverts = [data]"
            />
          </template>
        </Column>
      </DataTable>
    </template>

    <ExplicationDoubleDialog
      :mois="comparaison.mois"
      :ecarts="ouverts"
      @close="ouverts = []"
      @change="explique"
    />
  </div>
</template>

<style scoped>
.comparaison {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.syntheses {
  display: flex;
  flex-wrap: wrap;
  align-items: start;
  gap: var(--sy-space-4) 2rem;
  overflow-x: auto;
}

.synthese {
  border-collapse: collapse;
  font-size: 0.9rem;
}

.synthese th,
.synthese td {
  padding: 0.3rem 0.6rem;
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
  font-weight: 400;
}

.synthese thead th {
  font-weight: 600;
}

.synthese .droite {
  text-align: right;
}

.synthese td.droite {
  white-space: nowrap;
}

.lien {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  text-decoration: underline;
  text-underline-offset: 0.2em;
  cursor: pointer;
}

.lien[aria-pressed='true'] {
  font-weight: 600;
}

.toolbar,
.ensemble {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
}

.ensemble {
  align-items: center;
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.field > span:first-child {
  font-size: 0.85rem;
}

.filtre {
  width: 12rem;
}

.fichiers {
  display: flex;
  gap: var(--sy-space-2);
  margin-left: auto;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.ecarts :deep(.cocher) {
  width: 3rem;
}

.ecarts :deep(.p-datatable-tbody > tr > td) {
  vertical-align: top;
}

.ecarts :deep(.droite) {
  text-align: right;
  white-space: nowrap;
}

.ecarts :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.ecarts :deep(.explication-col) {
  width: 32%;
}

.motif {
  margin: var(--sy-space-1) 0 0;
}

.petit {
  font-size: 0.8rem;
}

.etroit {
  display: none;
}

.erreur {
  color: var(--sy-danger);
}

@media (max-width: 768px) {
  .etroit {
    display: block;
    margin-top: var(--sy-space-1);
  }

  .ecarts :deep(.large) {
    display: none;
  }
}
</style>
