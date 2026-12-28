<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'
import { useToast } from 'primevue/usetoast'

import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import { montant, signe } from '@/features/paie/api/calcul'
import {
  ANOMALIES,
  fetchControle,
  fetchControleFichier,
  type CauseEcart,
  type Controle,
  type EcartAgent,
  type GenreEcart,
  type Justification,
  type TotauxMois,
} from '@/features/paie/api/controle'
import { fetchPeriodes, type PeriodePaie } from '@/features/paie/api/periodes'
import JustificationDialog from '@/features/paie/components/JustificationDialog.vue'
import RappelsDouble from '@/features/paie/components/RappelsDouble.vue'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, localDate, nomMois } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

// « État de contrôle »: each agent's pay against the month before, or any earlier one, with the
// cause of every difference (control report D1 to D17). An anomaly is justified here, and the
// closing waits for it. The filters apply on the screen: the report of a month in progress takes
// seconds to compute.
const props = defineProps<{ moisDemande?: string | null }>()
const auth = useAuthStore()
const toast = useToast()

const periodes = ref<PeriodePaie[]>([])
const mois = ref<string | null>(null)
/** Null: the month just before. */
const reference = ref<string | null>(null)
const controle = ref<Controle | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const unites = ref<NoeudUnite[]>([])
const unite = ref<number | null>(null)
const cause = ref<string | null>(null)
const minimum = ref<number | null>(null)
const ouverts = ref<EcartAgent[]>([])

const capitale = (nom: string) => nom.charAt(0).toUpperCase() + nom.slice(1)
const rapport = computed(() => controle.value?.rapport ?? null)

const choixMois = computed(() =>
  periodes.value.map((p) => ({
    value: p.mois,
    label: `${capitale(nomMois(p.mois))} (${p.etat_libelle.toLowerCase()})`,
  })),
)
const choixReferences = computed(() =>
  (controle.value?.references ?? []).map((m) => ({ value: m, label: capitale(nomMois(m)) })),
)
const choisie = computed({
  get: () => rapport.value?.reference ?? null,
  set: (valeur) => {
    reference.value = valeur
    load()
  },
})

onMounted(async () => {
  fetchUnites()
    .then((toutes) => (unites.value = arbreUnites(toutes)))
    .catch(() => (unites.value = []))
  try {
    periodes.value = await fetchPeriodes()
    const premiere =
      periodes.value.find((p) => p.mois === props.moisDemande) ??
      periodes.value.find((p) => p.etat === 'en_cours') ??
      periodes.value[0]
    mois.value = premiere?.mois ?? null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  if (!mois.value) loading.value = false
})

let appel = 0
async function load() {
  if (!mois.value) return
  const n = ++appel
  loading.value = true
  error.value = null
  try {
    const recu = await fetchControle(mois.value, reference.value)
    if (n !== appel) return
    controle.value = recu
    ouverts.value = []
  } catch (e) {
    if (n !== appel) return
    controle.value = null
    error.value = messagesErreur(e).join(' ')
  } finally {
    if (n === appel) loading.value = false
  }
}

watch(mois, () => {
  reference.value = null
  controle.value = null
  cause.value = null
  load()
})

const uniteSelection = computed({
  get: () => (unite.value ? { [String(unite.value)]: true } : null),
  set: (selection: Record<string, boolean> | null) => {
    const key = selection && Object.keys(selection)[0]
    unite.value = key ? Number(key) : null
  },
})

/** Only the causes of this report, in their order of display. */
const choixCauses = computed(() => {
  const vues = new Map<string, string>()
  for (const li of rapport.value?.agents ?? []) {
    for (const c of li.causes) vues.set(c.code, c.libelle)
  }
  return [
    ...(anomalies.value ? [{ value: ANOMALIES, label: 'Anomalies' }] : []),
    ...[...vues]
      .map(([value, label]) => ({ value, label }))
      .sort((a, b) => a.label.localeCompare(b.label, 'fr')),
  ]
})

const visibles = computed(() =>
  (rapport.value?.agents ?? []).filter(
    (li) =>
      (!unite.value || li.unites.includes(unite.value)) &&
      (!cause.value ||
        li.causes.some((c) => (cause.value === ANOMALIES ? c.anomalie : c.code === cause.value))) &&
      (!minimum.value || Math.abs(Number(li.ecart)) >= minimum.value),
  ),
)

const restante = (c: CauseEcart) => c.anomalie && !c.justification?.valable
const toutesCauses = computed(() => (rapport.value?.agents ?? []).flatMap((li) => li.causes))
const anomalies = computed(() => toutesCauses.value.filter((c) => c.anomalie).length)
const aJustifier = computed(() => toutesCauses.value.filter(restante).length)
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`

/** No line breaks inside « », nor before a colon. */
const lie = (texte: string) =>
  texte
    .replace(/« /g, '«\u00a0')
    .replace(/ ([»:;])/g, '\u00a0$1')
    .replace(/(\d) h/g, '$1\u00a0h')

const TOTAUX: { champ: keyof TotauxMois; libelle: string }[] = [
  { champ: 'agents', libelle: 'Agents payés' },
  { champ: 'total_brut', libelle: 'Total brut' },
  { champ: 'avantages', libelle: 'Avantages légaux' },
  { champ: 'total_retenues', libelle: 'Total des retenues' },
  { champ: 'net', libelle: 'Net à payer' },
]
const totaux = computed(() => {
  const t = rapport.value?.totaux
  if (!t) return []
  return TOTAUX.map(({ champ, libelle }) => {
    const avant = t.avant[champ]
    const apres = t.apres[champ]
    const nombre = champ === 'agents'
    const ecart = Number(apres) - Number(avant)
    return {
      champ,
      libelle,
      avant: nombre ? String(avant) : montant(String(avant)),
      apres: nombre ? String(apres) : montant(String(apres)),
      ecart: nombre ? `${ecart > 0 ? '+' : ''}${ecart}`.replace('-', '−') : signe(ecart),
    }
  })
})
const GENRES: { genre: GenreEcart; libelle: string }[] = [
  { genre: 'entree', libelle: 'Entrées' },
  { genre: 'sortie', libelle: 'Sorties' },
  { genre: 'variation', libelle: 'Variations' },
]

const libelleCause = (li: EcartAgent, code: string) =>
  li.causes.find((c) => c.code === code)?.libelle ?? code
const jour = (iso: string) => formatDate(localDate(new Date(iso)))

// The justification of an anomaly.
const peutJustifier = computed(
  () => Boolean(controle.value?.modifiable) && auth.can('paie.justifier_ecarts'),
)
const ouvert = ref<{ agent: EcartAgent; cause: CauseEcart } | null>(null)

function change(justification: Justification | null) {
  ouvert.value!.cause.justification = justification
  ouvert.value = null
  toast.add({
    severity: 'success',
    summary: justification ? 'Écart justifié' : 'Justification retirée',
    life: 4000,
  })
}

// The files, with the rows on screen.
const enCours = ref<'pdf' | 'excel' | null>(null)
const refus = ref<string | null>(null)
async function exporter(format: 'pdf' | 'excel') {
  if (enCours.value || !mois.value) return
  enCours.value = format
  refus.value = null
  try {
    telecharger(
      await fetchControleFichier(format, mois.value, reference.value, {
        unite: unite.value,
        cause: cause.value,
        minimum: minimum.value,
      }),
    )
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    enCours.value = null
  }
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="controle-error">
    L'état de contrôle n'a pas pu être chargé : {{ error }}
  </Message>
  <p v-if="!loading && !error && !choixMois.length" class="sy-muted empty">
    Aucun mois de paie n'est ouvert.
  </p>

  <template v-if="choixMois.length">
    <div class="toolbar" role="search" aria-label="Choisir les mois et filtrer les écarts">
      <label class="field">
        <span class="sy-muted">Mois</span>
        <Select
          v-model="mois"
          :options="choixMois"
          option-label="label"
          option-value="value"
          aria-label="Mois"
          data-test="controle-mois"
        />
      </label>
      <label v-if="choixReferences.length" class="field">
        <span class="sy-muted">Comparé à</span>
        <Select
          v-model="choisie"
          :options="choixReferences"
          option-label="label"
          option-value="value"
          aria-label="Comparé à"
          data-test="controle-reference"
        />
      </label>
      <template v-if="rapport">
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
            data-test="controle-unite"
          />
        </label>
        <label class="field">
          <span class="sy-muted">Cause</span>
          <Select
            v-model="cause"
            :options="choixCauses"
            option-label="label"
            option-value="value"
            placeholder="Toutes"
            aria-label="Cause"
            show-clear
            class="filtre"
            data-test="controle-cause"
          />
        </label>
        <label class="field">
          <span class="sy-muted">Écart d'au moins (USD)</span>
          <InputNumber
            v-model="minimum"
            :min="0"
            :max-fraction-digits="2"
            locale="fr-FR"
            aria-label="Écart d'au moins"
            class="minimum"
            data-test="controle-minimum"
          />
        </label>
        <div class="fichiers">
          <Button
            label="PDF"
            icon="pi pi-file-pdf"
            severity="secondary"
            outlined
            size="small"
            aria-label="Télécharger l'état de contrôle en PDF"
            :loading="enCours === 'pdf'"
            data-test="controle-pdf"
            @click="exporter('pdf')"
          />
          <Button
            label="Excel"
            icon="pi pi-file-excel"
            severity="secondary"
            outlined
            size="small"
            aria-label="Télécharger l'état de contrôle en Excel"
            :loading="enCours === 'excel'"
            data-test="controle-excel"
            @click="exporter('excel')"
          />
        </div>
      </template>
    </div>
    <small v-if="refus" class="erreur" role="alert" data-test="controle-refus">{{ refus }}</small>

    <p v-if="loading && !controle" class="sy-muted empty" data-test="controle-attente">
      Comparaison des deux mois…
    </p>
    <p v-else-if="controle && !rapport" class="sy-muted empty" data-test="controle-sans-reference">
      Rien à comparer : le mois précédent n'a pas de chiffres enregistrés. Ce mois peut être clôturé
      sans état de contrôle.
    </p>

    <template v-if="rapport && controle">
      <Message
        v-if="!controle.habituelle"
        severity="info"
        :closable="false"
        class="message"
        data-test="controle-etat"
      >
        Comparaison pour information : seule celle avec le mois précédent compte pour la clôture.
      </Message>
      <Message
        v-else-if="aJustifier"
        severity="warn"
        :closable="false"
        class="message"
        data-test="controle-etat"
      >
        <strong>{{ pluriel(aJustifier, 'écart') }} sans cause enregistrée</strong> : corrigez le
        dossier ou justifiez par écrit. La clôture attend.
        <Button
          v-if="cause !== ANOMALIES"
          label="Voir les anomalies"
          severity="secondary"
          outlined
          class="vers"
          size="small"
          data-test="controle-voir-anomalies"
          @click="cause = ANOMALIES"
        />
      </Message>
      <Message
        v-else
        severity="success"
        :closable="false"
        class="message"
        data-test="controle-etat"
      >
        Chaque écart a une cause enregistrée<template v-if="anomalies"
          >, sauf {{ pluriel(anomalies, 'écart') }} justifié{{ anomalies > 1 ? 's' : '' }} par
          écrit</template
        >.
        <template v-if="controle.enregistre">
          État enregistré à la soumission de la clôture : il ne change plus.
        </template>
      </Message>
      <Message
        v-if="rapport.incomplets.length"
        severity="warn"
        :closable="false"
        class="message"
        data-test="controle-incomplets"
      >
        À compléter, non comparés :
        {{ rapport.incomplets.map((i) => `${i.agent_nom} (${i.matricule})`).join(', ') }}.
      </Message>

      <RappelsDouble
        v-if="rapport.rappels_double_paie?.length"
        :rappels="rapport.rappels_double_paie"
        class="message"
      />

      <div class="syntheses">
        <table class="synthese" data-test="controle-totaux">
          <thead>
            <tr>
              <th scope="col">Totaux</th>
              <th scope="col" class="droite">{{ capitale(nomMois(rapport.reference)) }}</th>
              <th scope="col" class="droite">{{ capitale(nomMois(rapport.mois)) }}</th>
              <th scope="col" class="droite">Écart</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in totaux" :key="t.champ" :data-test="`controle-total-${t.champ}`">
              <th scope="row">{{ t.libelle }}</th>
              <td class="droite sy-num">{{ t.avant }}</td>
              <td class="droite sy-num">{{ t.apres }}</td>
              <td class="droite sy-num">{{ t.ecart }}</td>
            </tr>
          </tbody>
        </table>
        <table class="synthese" data-test="controle-rapprochement">
          <thead>
            <tr>
              <th scope="col">Du net au net</th>
              <th scope="col" class="droite">Agents</th>
              <th scope="col" class="droite">Effet (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="g in GENRES" :key="g.genre">
              <th scope="row">{{ g.libelle }}</th>
              <td class="droite sy-num">{{ rapport.rapprochement[g.genre].agents }}</td>
              <td class="droite sy-num">{{ signe(rapport.rapprochement[g.genre].ecart) }}</td>
            </tr>
            <tr>
              <th scope="row">Sans écart</th>
              <td class="droite sy-num">{{ rapport.inchanges }}</td>
              <td />
            </tr>
          </tbody>
        </table>
      </div>

      <DataTable
        v-model:expanded-rows="ouverts"
        :value="visibles"
        :loading="loading"
        data-key="agent"
        paginator
        :rows="25"
        :always-show-paginator="false"
        class="ecarts"
        data-test="controle-ecarts"
      >
        <template #empty>
          <p class="sy-muted empty">
            {{
              rapport.agents.length
                ? 'Aucun écart ne correspond à ces filtres.'
                : 'Aucun écart entre les deux mois.'
            }}
          </p>
        </template>
        <Column expander class="deplier" />
        <Column header="Agent">
          <template #body="{ data }">
            <div>{{ data.agent_nom }}</div>
            <div class="sy-muted petit">
              <span class="sy-num">{{ data.matricule }}</span
              ><template v-if="data.unite_nom">, {{ data.unite_nom }}</template>
            </div>
          </template>
        </Column>
        <Column header="Net avant" class="droite">
          <template #body="{ data }">
            <span class="sy-num">{{
              data.genre === 'entree' ? '—' : montant(data.net_avant)
            }}</span>
          </template>
        </Column>
        <Column header="Net après" class="droite">
          <template #body="{ data }">
            <span class="sy-num">{{
              data.genre === 'sortie' ? '—' : montant(data.net_apres)
            }}</span>
          </template>
        </Column>
        <Column header="Écart" class="droite">
          <template #body="{ data }">
            <strong class="sy-num" data-test="controle-ecart">{{ signe(data.ecart) }}</strong>
          </template>
        </Column>
        <Column header="Causes" class="causes-col">
          <template #body="{ data }">
            <ul class="causes">
              <li v-for="c in data.causes" :key="c.code" data-test="controle-ligne-cause">
                <div>
                  <Tag
                    :value="c.libelle"
                    :severity="
                      restante(c) ? 'danger' : c.anomalie ? 'warn' : ('secondary' as const)
                    "
                  />
                  <span class="detail">{{ lie(c.detail) }}</span>
                </div>
                <p v-if="c.justification" class="justification" data-test="controle-justification">
                  « {{ c.justification.motif }} »
                  <span class="sy-muted petit">
                    <template v-if="c.justification.auteur">{{ c.justification.auteur }}, </template
                    >le {{ jour(c.justification.le) }}
                  </span>
                  <span v-if="!c.justification.valable" class="erreur petit">
                    L'écart a changé depuis : à justifier à nouveau.
                  </span>
                </p>
                <Button
                  v-if="c.anomalie && peutJustifier"
                  :label="c.justification ? 'Corriger la justification' : 'Justifier'"
                  icon="pi pi-pencil"
                  size="small"
                  severity="secondary"
                  outlined
                  class="justifier"
                  :aria-label="`Justifier l'écart de ${data.agent_nom}, ${c.libelle.toLowerCase()}`"
                  data-test="controle-justifier"
                  @click="ouvert = { agent: data, cause: c }"
                />
              </li>
            </ul>
          </template>
        </Column>
        <template #expansion="{ data }">
          <p v-if="!data.rubriques.length" class="sy-muted note">
            {{
              data.genre === 'entree'
                ? "L'agent n'était pas payé le mois comparé."
                : "L'agent n'est plus payé ce mois."
            }}
          </p>
          <table v-else class="synthese rubriques" data-test="controle-rubriques">
            <thead>
              <tr>
                <th scope="col">Rubrique</th>
                <th scope="col" class="droite">Avant</th>
                <th scope="col" class="droite">Après</th>
                <th scope="col" class="droite">Effet sur le net</th>
                <th scope="col">Causes</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in data.rubriques" :key="r.cle">
                <th scope="row">{{ r.libelle }}</th>
                <td class="droite sy-num">{{ montant(r.avant) }}</td>
                <td class="droite sy-num">{{ montant(r.apres) }}</td>
                <td class="droite sy-num">{{ signe(r.effet) }}</td>
                <td>{{ r.causes.map((c: string) => libelleCause(data, c)).join(', ') }}</td>
              </tr>
            </tbody>
          </table>
        </template>
      </DataTable>
    </template>
  </template>

  <JustificationDialog
    v-if="mois"
    :mois="mois"
    :ecart="ouvert"
    @close="ouvert = null"
    @change="change"
  />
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

.filtre {
  width: 12rem;
}

.minimum :deep(input) {
  width: 10rem;
}

.fichiers {
  display: flex;
  gap: var(--sy-space-2);
  margin-left: auto;
}

.message {
  margin-top: var(--sy-space-3);
}

.vers {
  margin-left: var(--sy-space-2);
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.syntheses {
  display: flex;
  flex-wrap: wrap;
  align-items: start;
  gap: var(--sy-space-4) var(--sy-space-5, 2rem);
  margin: var(--sy-space-4) 0;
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
  white-space: nowrap;
}

.ecarts :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.ecarts :deep(.deplier) {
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

.ecarts :deep(.causes-col) {
  width: 45%;
}

.causes {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.detail {
  margin-left: var(--sy-space-2);
}

.justifier {
  margin-top: var(--sy-space-1);
}

.justification {
  margin: var(--sy-space-1) 0 0;
}

.petit {
  font-size: 0.8rem;
}

.note {
  margin: 0;
}

.erreur {
  color: var(--sy-danger);
}
</style>
