<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'

import { formatMinutes } from '@/features/agents/api/heuresSup'
import { useAuthStore } from '@/features/auth/stores/auth'
import BulletinButton from '@/features/paie/components/BulletinButton.vue'
import CalculAgentDialog from '@/features/paie/components/CalculAgentDialog.vue'
import RappelsDouble from '@/features/paie/components/RappelsDouble.vue'
import {
  fetchCalcul,
  montant,
  signe,
  type Calcul,
  type LigneCalcul,
  type RappelSansPaie,
  type SourceCalcul,
} from '@/features/paie/api/calcul'
import { fetchPeriodes, type PeriodePaie } from '@/features/paie/api/periodes'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, localDate, nomMois } from '@/shared/utils/dates'

// The month's gains, benefits, deductions and net pay, agent by agent (base salary D11 to D13,
// seniority bonus D9, housing and transport D10, family D12, deductions D14, variable items D6, D7,
// D24, retroactive adjustments D18): computed at each display until the closing is submitted, then as it saved them (payroll
// run D21).
const props = defineProps<{ moisDemande?: string | null }>()
const auth = useAuthStore()
const mois = ref<string | null>(null)
const periodes = ref<PeriodePaie[]>([])
const calcul = ref<Calcul | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const texte = ref('')
const problemesSeuls = ref(false)
const attentesSeules = ref(false)
const ouvert = ref<{ id: number; nom: string } | null>(null)

const choix = computed(() =>
  periodes.value.map((p) => ({
    value: p.mois,
    label: `${capitale(nomMois(p.mois))} (${p.etat_libelle.toLowerCase()})`,
  })),
)
/** Closed before the figures were saved (payroll run D5). */
const sansChiffres = computed(() => {
  const periode = periodes.value.find((p) => p.mois === mois.value)
  return periode?.etat === 'cloturee' && periode.chiffres === null
})

function capitale(nom: string) {
  return nom.charAt(0).toUpperCase() + nom.slice(1)
}

onMounted(async () => {
  try {
    periodes.value = await fetchPeriodes()
    const choisie =
      periodes.value.find((p) => p.mois === props.moisDemande) ??
      periodes.value.find((p) => p.etat === 'en_cours') ??
      periodes.value[0]
    mois.value = choisie?.mois ?? null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  if (!mois.value) loading.value = false
})

async function load() {
  const demande = mois.value
  if (!demande) return
  error.value = null
  calcul.value = null
  loading.value = !sansChiffres.value
  if (sansChiffres.value) return
  try {
    const recu = await fetchCalcul(demande)
    if (mois.value === demande) calcul.value = recu
  } catch (e) {
    if (mois.value === demande) error.value = messagesErreur(e).join(' ')
  } finally {
    if (mois.value === demande) loading.value = false
  }
}

watch(mois, () => {
  problemesSeuls.value = false
  attentesSeules.value = false
  load()
})

/** Where the absences and the overtime come from (variable items D24). */
const SOURCES: Record<SourceCalcul, { severity: string; texte: string }> = {
  valide: {
    severity: 'success',
    texte:
      'Absences et heures supplémentaires du relevé validé : ce mois ne bouge plus avec elles.',
  },
  provisoire: {
    severity: 'warn',
    texte:
      "Chiffres provisoires : le relevé pour la paie de ce mois n'est pas encore validé. " +
      'Les absences et les heures supplémentaires sont celles du jour.',
  },
  anterieur: {
    severity: 'info',
    texte:
      'Ce mois précède le premier relevé pour la paie : ses absences et ses heures ' +
      'supplémentaires sont celles du jour.',
  },
}

const sansPaie = (r: RappelSansPaie) => {
  const combien = r.problemes.length ? 'à compléter' : `${signe(r.net)} USD`
  const de = r.mois.length ? `, ${r.mois.map(nomMois).join(', ')}` : ''
  return `${r.agent_nom} (${r.matricule}), ${combien}${de}`
}

/** A date and time of the API as a local dd/mm/yyyy. */
const jour = (iso: string) => formatDate(localDate(new Date(iso)))

const somme = (...montants: (string | null)[]) =>
  montants.includes(null) ? null : String(montants.reduce((total, m) => total + Number(m), 0))

const simplifie = (s: string) =>
  s
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()

const visibles = computed<LigneCalcul[]>(() => {
  const mots = simplifie(texte.value).split(/\s+/).filter(Boolean)
  return (calcul.value?.agents ?? []).filter((li) => {
    if (problemesSeuls.value && !li.problemes.length) return false
    if (attentesSeules.value && !li.cnss_en_attente) return false
    const contenu = simplifie(`${li.matricule} ${li.agent_nom}`)
    return mots.every((mot) => contenu.includes(mot))
  })
})

/** Those that may be negative. */
const SIGNES = ['total_rappels', 'retenue_trop_percu', 'total_decompte']

/** The totals in the order of the payslip; an employer share without a rate has none. */
const totaux = computed(() => {
  const c = calcul.value
  if (!c) return []
  const t = c.total
  const ajoutes = (nature: string) =>
    c.elements.filter((e) => e.nature === nature).map((e) => ({ ...e, cle: e.code }))
  return [
    { cle: 'salaire_base', libelle: 'Salaires de base', montant: t.salaire_base },
    { cle: 'prime_anciennete', libelle: "Primes d'ancienneté", montant: t.prime_anciennete },
    { cle: 'prime_interim', libelle: "Primes d'intérim", montant: t.prime_interim },
    { cle: 'heures_sup', libelle: 'Heures supplémentaires', montant: t.heures_sup },
    { cle: 'allocations', libelle: 'Allocations familiales', montant: t.allocations },
    ...(c.scolarite
      ? [{ cle: 'prime_scolarite', libelle: 'Prime de scolarité', montant: t.prime_scolarite }]
      : []),
    ...ajoutes('gain'),
    { cle: 'total_brut', libelle: 'Total brut', montant: t.total_brut },
    { cle: 'logement', libelle: 'Logement', montant: t.logement },
    { cle: 'transport', libelle: 'Transport payé', montant: t.transport },
    ...ajoutes('avantage_legal'),
    { cle: 'retenue', libelle: 'Retenues pour absence', montant: t.retenue },
    ...c.retenues.map((r) => ({ ...r, cle: r.code })),
    ...(Number(t.rattrapage_cnss)
      ? [
          {
            cle: 'rattrapage_cnss',
            libelle: 'CNSS de mois passés',
            montant: t.rattrapage_cnss,
          },
        ]
      : []),
    { cle: 'retenue_decision', libelle: 'Retenues sur décision', montant: t.retenue_decision },
    ...ajoutes('retenue'),
    ...(Number(t.retenue_trop_percu)
      ? [{ cle: 'retenue_trop_percu', libelle: 'Trop-perçu', montant: t.retenue_trop_percu! }]
      : []),
    ...(Number(t.retenue_prets)
      ? [{ cle: 'retenue_prets', libelle: 'Prêts et avances', montant: t.retenue_prets! }]
      : []),
    { cle: 'total_retenues', libelle: 'Total des retenues', montant: t.total_retenues },
    { cle: 'net', libelle: 'Net à payer', montant: t.net },
    ...(Number(t.total_rappels) || c.rappels
      ? [{ cle: 'total_rappels', libelle: 'dont rappels', montant: t.total_rappels! }]
      : []),
    ...(c.decomptes
      ? [{ cle: 'total_decompte', libelle: 'dont décomptes finals', montant: t.total_decompte! }]
      : []),
    ...c.patronales.map((r) => ({ ...r, cle: r.code })),
    ...ajoutes('cotisation_patronale'),
  ]
})
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="calcul-error">
    Le calcul n'a pas pu être chargé : {{ error }}
  </Message>

  <p v-if="!loading && !error && !choix.length" class="sy-muted empty" data-test="calcul-vide">
    Aucun mois de paie n'est ouvert.
  </p>

  <template v-if="choix.length">
    <div class="toolbar">
      <label class="field">
        <span class="sy-muted">Mois</span>
        <Select
          v-model="mois"
          :options="choix"
          option-label="label"
          option-value="value"
          aria-label="Mois"
          data-test="calcul-mois"
        />
      </label>
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Matricule ou nom"
          aria-label="Rechercher un agent"
          data-test="calcul-search"
        />
      </IconField>
      <label v-if="calcul?.problemes" class="problemes">
        <Checkbox v-model="problemesSeuls" binary data-test="calcul-filtre" />
        <span data-test="calcul-nombre">
          {{ calcul.problemes }} agent{{ calcul.problemes > 1 ? 's' : '' }} à compléter
        </span>
      </label>
      <label v-if="calcul?.affiliations_en_attente" class="problemes">
        <Checkbox v-model="attentesSeules" binary data-test="calcul-filtre-cnss" />
        <span data-test="calcul-nombre-cnss">
          {{ calcul.affiliations_en_attente }} sans numéro CNSS
        </span>
      </label>
      <BulletinButton
        v-if="mois && calcul?.enregistre"
        :key="mois"
        :mois="mois"
        class="bulletins"
      />
    </div>

    <p v-if="sansChiffres" class="sy-muted empty" data-test="calcul-sans-chiffres">
      Ce mois a été clôturé avant l'enregistrement des chiffres : il n'en a pas.
    </p>
    <Message
      v-else-if="calcul?.enregistre"
      severity="success"
      icon="pi pi-lock"
      :closable="false"
      class="source"
      data-test="calcul-nature"
    >
      <strong>Chiffres enregistrés</strong> le {{ jour(calcul.enregistre.le) }}, à la soumission de
      la clôture ({{ calcul.enregistre.statut_libelle.toLowerCase() }}). Ils ne suivent plus les
      dossiers ni les barèmes.
    </Message>
    <Message
      v-else-if="calcul"
      severity="info"
      :closable="false"
      class="source"
      data-test="calcul-nature"
    >
      <strong>Simulation</strong> du jour, non enregistrée : elle suit les dossiers, le relevé du
      mois et les barèmes. Les chiffres s'enregistrent quand la clôture est soumise.
    </Message>

    <p v-if="!sansChiffres" class="sy-muted note" data-test="calcul-note">
      Le total brut réunit le salaire de base, la prime d'ancienneté, les primes d'intérim, les
      heures supplémentaires, les allocations familiales, la prime de scolarité et les gains ajoutés
      dans « Rubriques », avant les retenues. Le transport n'est pas payé pendant la maladie et la
      maternité. La CNSS, l'IPR et la cotisation syndicale se calculent sur le salaire de base moins
      les absences injustifiées ; la CNSS est nulle tant que l'agent n'a pas de numéro, puis celle
      des mois passés est retenue.
    </p>

    <template v-if="calcul">
      <Message
        :severity="SOURCES[calcul.source].severity"
        :closable="false"
        class="source"
        data-test="calcul-source"
      >
        {{ SOURCES[calcul.source].texte }}
        <template v-if="calcul.corrections">
          Il corrige aussi des mois passés pour {{ calcul.corrections }} agent{{
            calcul.corrections > 1 ? 's' : ''
          }}
          :
          {{
            calcul.rappels === undefined
              ? 'ces corrections ne sont pas payées avec ce mois.'
              : calcul.rappels_double_paie?.length
                ? 'leur différence est réglée en rappels, sauf pour les mois de la double paie.'
                : 'leur différence est réglée en rappels.'
          }}
        </template>
        <RouterLink
          v-if="mois && auth.can('agents.view_absences_paie')"
          :to="{ name: 'agents-absences-paie', query: { mois } }"
          data-test="calcul-lien-releve"
          >Voir le relevé</RouterLink
        >
      </Message>
      <Message
        v-if="calcul.heures_sans_service.length"
        severity="warn"
        :closable="false"
        class="source"
        data-test="calcul-sans-service"
      >
        Heures supplémentaires non payées, l'agent n'étant plus en service ce mois :
        {{
          calcul.heures_sans_service
            .map((h) => `${h.agent_nom} (${h.matricule}), ${formatMinutes(h.minutes)}`)
            .join(' ; ')
        }}.
      </Message>
    </template>

    <p v-if="calcul?.rappels" class="sy-muted note" data-test="calcul-rappels">
      Les rappels règlent ce que des décisions tardives changent aux mois clôturés, pour
      {{ calcul.rappels }} agent{{ calcul.rappels > 1 ? 's' : '' }}. Les totaux les comprennent ;
      «&nbsp;Voir&nbsp;» en donne les mois, les lignes et les causes.
    </p>
    <Message
      v-if="calcul?.rappels_sans_paie?.length"
      severity="warn"
      :closable="false"
      class="source"
      data-test="calcul-rappels-sans-paie"
    >
      Rappels non réglés, l'agent n'étant plus payé ce mois ; préparez son décompte final dans «
      Décomptes finals » :
      {{ calcul.rappels_sans_paie.map(sansPaie).join(' ; ') }}.
    </Message>
    <RappelsDouble
      v-if="calcul?.rappels_double_paie?.length"
      :rappels="calcul.rappels_double_paie"
      class="source"
    />
    <Message
      v-if="calcul?.saisies_sans_service.length"
      severity="warn"
      :closable="false"
      class="source"
      data-test="calcul-saisies-sans-service"
    >
      Éléments du mois non comptés, l'agent n'étant pas en service ce mois :
      {{
        calcul.saisies_sans_service
          .map((s) => `${s.agent_nom} (${s.matricule}), ${s.rubrique}, ${montant(s.montant)} USD`)
          .join(' ; ')
      }}.
    </Message>

    <dl v-if="calcul" class="totaux" data-test="calcul-totaux">
      <div v-for="t in totaux" :key="t.cle">
        <dt class="sy-muted">{{ t.libelle }}</dt>
        <dd class="sy-num" :data-test="`total-${t.cle}`">
          <template v-if="t.montant !== null"
            >{{ SIGNES.includes(t.cle) ? signe(t.montant) : montant(t.montant) }} USD</template
          >
          <span v-else class="sy-muted">{{ 'nature' in t ? 'montant' : 'taux' }} à renseigner</span>
        </dd>
      </div>
      <p v-if="calcul.problemes" class="sy-muted hors-total" data-test="calcul-hors-total">
        Sans les agents à compléter.
      </p>
    </dl>

    <DataTable
      v-if="!sansChiffres"
      :value="visibles"
      :loading="loading"
      data-key="agent"
      paginator
      :rows="25"
      :always-show-paginator="false"
      class="calcul"
      data-test="calcul"
    >
      <template #empty>
        <p v-if="!loading && !error" class="sy-muted empty">
          {{
            calcul?.agents.length
              ? 'Aucun agent ne correspond à ces filtres.'
              : 'Aucun agent en service ce mois.'
          }}
        </p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <div>{{ data.agent_nom }}</div>
          <div class="sy-muted sy-num petit">{{ data.matricule }}</div>
          <div class="sy-muted petit" data-test="calcul-grade">
            {{ data.grade ?? 'sans grade' }}
          </div>
        </template>
      </Column>
      <Column header="Jours dus" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ data.jours_dus }}</span>
          <div v-if="data.jours_absence" class="sy-muted petit" data-test="calcul-injustifie">
            dont {{ data.jours_absence }} injustifié{{ data.jours_absence > 1 ? 's' : '' }}
          </div>
          <div v-if="data.jours_sans_transport" class="sy-muted petit" data-test="calcul-maladie">
            dont {{ data.jours_sans_transport }} maladie ou maternité
          </div>
        </template>
      </Column>
      <Column header="Salaire de base" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.salaire_base) }}</span>
        </template>
      </Column>
      <Column header="Ancienneté" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.prime_anciennete) }}</span>
        </template>
      </Column>
      <Column header="Variables" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{
            montant(somme(data.prime_interim, data.heures_sup, data.autres_gains))
          }}</span>
          <div
            v-if="Number(data.prime_interim)"
            class="sy-muted petit ligne"
            data-test="calcul-interim"
          >
            <span class="sy-num">{{ montant(data.prime_interim) }}</span> intérim
          </div>
          <div
            v-if="Number(data.heures_sup)"
            class="sy-muted petit ligne"
            data-test="calcul-heures"
          >
            <span class="sy-num">{{ montant(data.heures_sup) }}</span> h. sup.
          </div>
          <div
            v-if="Number(data.autres_gains)"
            class="sy-muted petit ligne"
            data-test="calcul-autres-gains"
          >
            <span class="sy-num">{{ montant(data.autres_gains) }}</span> autres
          </div>
        </template>
      </Column>
      <Column header="Famille" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.allocations) }}</span>
          <div
            v-if="Number(data.prime_scolarite)"
            class="sy-muted petit"
            data-test="calcul-scolarite"
          >
            <span class="sy-num">+ {{ montant(data.prime_scolarite) }}</span> scolarité
          </div>
        </template>
      </Column>
      <Column header="Total brut" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.total_brut) }}</span>
        </template>
      </Column>
      <Column header="Avantages" class="droite">
        <template #body="{ data }">
          <span class="sy-num" data-test="calcul-avantages-ligne">{{
            montant(somme(data.logement, data.transport, data.autres_avantages))
          }}</span>
          <div
            v-if="Number(data.transport_retenu)"
            class="sy-muted petit"
            data-test="calcul-transport-retenu"
          >
            transport : <span class="sy-num">{{ montant(data.transport_retenu) }}</span> retenu
          </div>
          <div
            v-if="Number(data.autres_avantages)"
            class="sy-muted petit ligne"
            data-test="calcul-autres-avantages"
          >
            dont <span class="sy-num">{{ montant(data.autres_avantages) }}</span> autres
          </div>
        </template>
      </Column>
      <Column header="Retenues" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.total_retenues) }}</span>
          <div
            v-if="Number(data.retenue)"
            class="sy-muted petit"
            data-test="calcul-retenue-absence"
          >
            dont <span class="sy-num">{{ montant(data.retenue) }}</span> absence
          </div>
          <div
            v-if="Number(data.retenue_decision)"
            class="sy-muted petit"
            data-test="calcul-retenue-decision"
          >
            dont <span class="sy-num">{{ montant(data.retenue_decision) }}</span> décision
          </div>
          <div
            v-if="Number(data.rattrapage_cnss)"
            class="sy-muted petit"
            data-test="calcul-rattrapage"
          >
            dont <span class="sy-num">{{ montant(data.rattrapage_cnss) }}</span> CNSS passée
          </div>
          <div
            v-if="Number(data.autres_retenues)"
            class="sy-muted petit"
            data-test="calcul-autres-retenues"
          >
            dont <span class="sy-num">{{ montant(data.autres_retenues) }}</span> autres
          </div>
          <div
            v-if="Number(data.retenue_trop_percu)"
            class="sy-muted petit"
            data-test="calcul-trop-percu"
          >
            dont <span class="sy-num">{{ signe(data.retenue_trop_percu) }}</span> trop-perçu
          </div>
          <div v-if="Number(data.retenue_prets)" class="sy-muted petit" data-test="calcul-prets">
            dont <span class="sy-num">{{ montant(data.retenue_prets) }}</span> prêts et avances
          </div>
        </template>
      </Column>
      <Column header="Net à payer" class="droite">
        <template #body="{ data }">
          <Tag
            v-if="data.problemes.length"
            value="À compléter"
            severity="warn"
            :title="data.problemes.join('\n')"
            data-test="calcul-a-completer"
          />
          <template v-else>
            <strong class="sy-num">{{ montant(data.net) }}</strong>
            <div v-if="Number(data.total_rappels)" class="sy-muted petit" data-test="calcul-rappel">
              dont <span class="sy-num">{{ signe(data.total_rappels) }}</span> rappels
            </div>
            <div
              v-if="Number(data.total_decompte)"
              class="sy-muted petit"
              data-test="calcul-decompte"
            >
              dont <span class="sy-num">{{ signe(data.total_decompte) }}</span> décompte final
            </div>
          </template>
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
            :aria-label="`Voir le calcul de ${data.agent_nom}`"
            data-test="calcul-voir"
            @click="ouvert = { id: data.agent, nom: data.agent_nom }"
          />
          <BulletinButton
            v-if="mois && calcul?.enregistre"
            :mois="mois"
            :agent="{ id: data.agent, nom: data.agent_nom }"
          />
        </template>
      </Column>
    </DataTable>
  </template>

  <CalculAgentDialog
    v-if="mois"
    :agent="ouvert"
    :mois="mois"
    :enregistre="Boolean(calcul?.enregistre)"
    @close="ouvert = null"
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
  font-size: 0.85rem;
}

.search {
  min-width: 16rem;
}

.bulletins {
  margin-left: auto;
}

.problemes {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
  min-height: 2.5rem;
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}

.totaux {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3) var(--sy-space-5, 2rem);
  align-items: end;
  margin: var(--sy-space-4) 0;
}

.totaux dt {
  font-size: 0.85rem;
}

.totaux dd {
  margin: 0;
  font-weight: 600;
  white-space: nowrap;
}

.hors-total {
  margin: 0;
  font-size: 0.85rem;
}

.calcul :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.ligne {
  white-space: nowrap;
}

.source {
  margin-top: var(--sy-space-3);
}

/* Eleven columns: tighter cells keep them all on a laptop screen. */
.calcul :deep(.p-datatable-thead > tr > th),
.calcul :deep(.p-datatable-tbody > tr > td) {
  padding-inline: 0.3rem;
}

.calcul :deep(.p-datatable-tbody > tr > td),
.calcul :deep(.p-datatable-column-title) {
  font-size: 0.9rem;
}

.calcul :deep(.droite) {
  text-align: right;
}

.calcul :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.calcul :deep(.droite .p-tag),
.calcul :deep(.droite .sy-num) {
  white-space: nowrap;
}

.petit {
  font-size: 0.8rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
