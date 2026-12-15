<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import {
  fetchCalculAgent,
  montant,
  type CalculAgent,
  type PeriodeCalcul,
} from '@/features/paie/api/calcul'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, nomMois } from '@/shared/utils/dates'

// How an agent's amounts are reached: the periods, the rates and the absences (base salary D11).
const props = defineProps<{ agent: { id: number; nom: string } | null; mois: string }>()
const emit = defineEmits<{ close: [] }>()

const detail = ref<CalculAgent | null>(null)
const error = ref<string | null>(null)

watch(
  () => props.agent,
  async (agent) => {
    detail.value = null
    error.value = null
    if (!agent) return
    try {
      const recu = await fetchCalculAgent(agent.id, props.mois)
      if (props.agent?.id === agent.id) detail.value = recu
    } catch (e) {
      if (props.agent?.id === agent.id) error.value = messagesErreur(e).join(' ')
    }
  },
  { immediate: true },
)

const ans = (n: number) => `${n} an${n > 1 ? 's' : ''}`
const jours = (n: number) => `${n} jour${n > 1 ? 's' : ''}`
const enfants = (n: number) => `${n} enfant${n > 1 ? 's' : ''}`

/** The dependants counted, never named (family D12). */
const famille = computed(() => {
  const f = detail.value?.famille
  if (!f) return ''
  const qui = [f.enfants ? enfants(f.enfants) : '', f.epouse ? 'épouse' : ''].filter(Boolean)
  return qui.join(' et ') || 'aucun dépendant'
})

const pourcent = (taux: string) => `${Number(taux).toLocaleString('fr-FR')} %`

/** « 2 × 20,00 + 30,00 » */
const calculFamille = (p: PeriodeCalcul) => {
  const f = detail.value!.famille
  return [
    f.enfants ? `${f.enfants} × ${montant(p.montant_enfant)}` : '',
    f.epouse ? montant(p.montant_epouse) : '',
  ]
    .filter(Boolean)
    .join(' + ')
}
</script>

<template>
  <Dialog
    :visible="agent !== null"
    modal
    :header="agent?.nom"
    :draggable="false"
    :style="{ width: '46rem' }"
    :breakpoints="{ '768px': '94vw' }"
    data-test="calcul-dialog"
    @update:visible="emit('close')"
  >
    <Message v-if="error" severity="error" :closable="false" data-test="calcul-dialog-error">
      {{ error }}
    </Message>
    <p v-else-if="!detail" class="sy-muted">Chargement…</p>
    <div v-else class="contenu">
      <p class="sy-muted intro">
        {{ detail.matricule }} · {{ nomMois(mois) }} · {{ jours(detail.jours_dus) }} dus sur
        {{ detail.base }} · ancienneté au {{ formatDate(`${mois}-01`) }} :
        {{ detail.annees ? ans(detail.annees) : "moins d'un an" }} ·
        <span data-test="calcul-cnss">{{
          detail.numero_cnss ? `CNSS ${detail.numero_cnss}` : 'affiliation à la CNSS en cours'
        }}</span>
        ·
        <span data-test="calcul-famille"
          >famille au {{ formatDate(detail.famille.au) }} : {{ famille }}</span
        >
      </p>

      <Message
        v-if="detail.problemes.length"
        severity="warn"
        :closable="false"
        data-test="calcul-problemes"
      >
        <p v-for="probleme in detail.problemes" :key="probleme" class="probleme">{{ probleme }}</p>
      </Message>

      <section v-for="p in detail.periodes" :key="p.du" class="periode" data-test="calcul-periode">
        <h3>
          Du {{ formatDate(p.du) }} au {{ formatDate(p.au) }}
          <span class="sy-muted">· grade {{ p.grades.join(', puis ') }}</span>
        </h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Rubrique</th>
              <th scope="col" class="droite">Par mois</th>
              <th scope="col" class="droite">Jours</th>
              <th scope="col" class="droite">Montant (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Salaire de base</td>
              <td class="droite sy-num">{{ montant(p.salaire_mensuel) }}</td>
              <td class="droite sy-num">{{ p.jours_dus }} / {{ detail.base }}</td>
              <td class="droite sy-num">{{ montant(p.salaire_base) }}</td>
            </tr>
            <tr v-if="detail.annees" data-test="calcul-anciennete">
              <td>
                Prime d'ancienneté
                <div class="sy-muted petit">
                  {{ montant(p.anciennete_annuelle) }} × {{ ans(detail.annees) }}
                </div>
              </td>
              <td class="droite sy-num">
                {{ montant(String(Number(p.anciennete_annuelle) * detail.annees)) }}
              </td>
              <td class="droite sy-num">{{ p.jours_dus }} / {{ detail.base }}</td>
              <td class="droite sy-num">{{ montant(p.prime_anciennete) }}</td>
            </tr>
            <tr
              v-if="detail.famille.enfants || detail.famille.epouse"
              data-test="calcul-allocations"
            >
              <td>
                Allocations familiales
                <div class="sy-muted petit">{{ calculFamille(p) }}</div>
              </td>
              <td class="droite sy-num">{{ montant(p.famille_mensuelle) }}</td>
              <td class="droite sy-num">{{ p.jours_dus }} / {{ detail.base }}</td>
              <td class="droite sy-num">{{ montant(p.allocations) }}</td>
            </tr>
            <tr data-test="calcul-logement">
              <td>Logement</td>
              <td class="droite sy-num">{{ montant(p.logement_mensuel) }}</td>
              <td class="droite sy-num">{{ p.jours_dus }} / {{ detail.base }}</td>
              <td class="droite sy-num">{{ montant(p.logement) }}</td>
            </tr>
            <tr>
              <td>
                Transport
                <div
                  v-if="p.jours_sans_transport"
                  class="sy-muted petit"
                  data-test="calcul-sans-transport"
                >
                  {{ jours(p.jours_sans_transport) }} de maladie ou maternité :
                  {{ montant(p.transport_retenu) }} retenu
                </div>
              </td>
              <td class="droite sy-num">{{ montant(p.transport_mensuel) }}</td>
              <td class="droite sy-num">
                {{ p.jours_dus - p.jours_sans_transport }} / {{ detail.base }}
              </td>
              <td class="droite sy-num">{{ montant(p.transport) }}</td>
            </tr>
            <tr v-if="p.jours_absence">
              <td>Retenue pour absence</td>
              <td class="droite sy-num">
                {{ montant(String(Number(p.salaire_mensuel) + Number(p.transport_mensuel))) }}
              </td>
              <td class="droite sy-num">{{ p.jours_absence }} / {{ detail.base }}</td>
              <td class="droite sy-num">− {{ montant(p.retenue) }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <div v-if="detail.prestation !== null">
        <p v-if="detail.scolarite" class="total" data-test="calcul-scolarite-detail">
          <span>
            Prime de scolarité
            <span class="sy-muted petit">
              <template v-if="detail.scolarite.enfants">
                {{ enfants(detail.scolarite.enfants) }} × {{ montant(detail.scolarite.montant) }},
                grade {{ detail.scolarite.grade }}, en entier
              </template>
              <template v-else>aucun enfant à charge</template>
            </span>
          </span>
          <span class="sy-num">{{ montant(detail.prime_scolarite) }} USD</span>
        </p>
        <p class="total" data-test="calcul-brut">
          <span>
            Total brut
            <span class="sy-muted petit">
              salaire de base + ancienneté + allocations{{ detail.scolarite ? ' + scolarité' : '' }}
            </span>
          </span>
          <strong class="sy-num">{{ montant(detail.total_brut) }} USD</strong>
        </p>
        <p class="total">
          <span>Logement et transport</span>
          <span class="sy-num" data-test="calcul-avantages">
            {{ montant(String(Number(detail.logement) + Number(detail.transport))) }} USD
          </span>
        </p>
      </div>

      <section v-if="detail.net !== null" class="periode">
        <h3>Retenues</h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Rubrique</th>
              <th scope="col" class="droite">Base</th>
              <th scope="col" class="droite">Taux</th>
              <th scope="col" class="droite">Montant (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="Number(detail.retenue)" data-test="calcul-retenue">
              <td colspan="3">Retenue pour absence</td>
              <td class="droite sy-num">{{ montant(detail.retenue) }}</td>
            </tr>
            <tr v-for="c in detail.retenues" :key="c.code" data-test="calcul-cotisation">
              <td>
                {{ c.libelle }}
                <div v-if="c.en_attente" class="sy-muted petit">
                  nulle tant que l'affiliation est en cours
                </div>
              </td>
              <td class="droite sy-num">{{ montant(c.base) }}</td>
              <td class="droite sy-num">{{ c.taux === null ? '—' : pourcent(c.taux) }}</td>
              <td class="droite sy-num">{{ montant(c.montant) }}</td>
            </tr>
          </tbody>
        </table>
        <p class="total net" data-test="calcul-total-retenues">
          <span>Total des retenues</span>
          <strong class="sy-num">{{ montant(detail.total_retenues) }} USD</strong>
        </p>
        <p class="total" data-test="calcul-net">
          <span>
            Net à payer
            <span class="sy-muted petit">total brut + logement + transport − retenues</span>
          </span>
          <strong class="sy-num">{{ montant(detail.net) }} USD</strong>
        </p>
        <p class="total" data-test="calcul-prestation">
          <span>
            Prestation
            <span class="sy-muted petit">salaire de base + transport − retenue pour absence</span>
          </span>
          <span class="sy-num">{{ montant(detail.prestation) }} USD</span>
        </p>
      </section>

      <section v-if="detail.patronales.length">
        <h3>À la charge de l'ARPTC, non retenu</h3>
        <p v-for="c in detail.patronales" :key="c.code" class="total" data-test="calcul-patronale">
          <span>
            {{ c.libelle }}
            <span v-if="c.taux !== null" class="sy-muted petit">
              {{ pourcent(c.taux) }} de {{ montant(c.base) }}
            </span>
          </span>
          <span v-if="c.montant !== null" class="sy-num">{{ montant(c.montant) }} USD</span>
          <span v-else class="sy-muted">taux à renseigner</span>
        </p>
      </section>

      <section v-if="detail.absences.length">
        <h3>Absences qui comptent pour la paie</h3>
        <ul class="absences">
          <li v-for="a in detail.absences" :key="a.du" data-test="calcul-absence">
            {{ a.type_nom }}, du {{ formatDate(a.du) }} au {{ formatDate(a.au) }} :
            {{ jours(a.jours) }}
            <span class="sy-muted">({{ a.effet.toLowerCase() }})</span>
          </li>
        </ul>
      </section>
    </div>
  </Dialog>
</template>

<style scoped>
.contenu {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.contenu p {
  margin: 0;
}

.intro::first-letter {
  text-transform: uppercase;
}

h3 {
  margin: 0 0 var(--sy-space-2);
  font-size: 0.95rem;
}

.periode {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: var(--sy-space-2);
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
}

th {
  font-size: 0.85rem;
  font-weight: 500;
}

.droite {
  text-align: right;
  white-space: nowrap;
}

.total {
  display: flex;
  justify-content: space-between;
  padding: 0 var(--sy-space-2);
}

.contenu .net {
  margin-top: var(--sy-space-3);
}

.absences {
  margin: 0;
  padding-left: 1.2rem;
}

.petit {
  font-size: 0.8rem;
}
</style>
