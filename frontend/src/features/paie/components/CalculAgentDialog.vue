<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import {
  fetchCalculAgent,
  montant,
  signe,
  type CalculAgent,
  type ElementCalcul,
  type PeriodeCalcul,
  type PretCalcul,
  type Rappel,
} from '@/features/paie/api/calcul'
import BulletinButton from '@/features/paie/components/BulletinButton.vue'
import { formatMinutes } from '@/features/agents/api/heuresSup'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, nomMois } from '@/shared/utils/dates'

// How an agent's amounts are reached: the periods, the rates and the absences (base salary D11),
// and what it settles of the closed months (retroactive adjustments D18).
const props = defineProps<{
  agent: { id: number; nom: string } | null
  mois: string
  /** The month has saved figures, so a payslip (payslip D24). */
  enregistre?: boolean
}>()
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

/** Four decimals at most: the amounts are computed from the salary, not from it. */
const tauxHoraire = (taux: string | null) =>
  Number(taux).toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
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

/** « + 3 jours », « − 2 h 30 » */
const ecart = (n: number, texte: string) => `${n < 0 ? '−' : '+'} ${texte}`

const correction = (c: CalculAgent['corrections'][number]) =>
  [
    ...c.jours.map((j) => `${ecart(j.jours, jours(Math.abs(j.jours)))} (${j.effet.toLowerCase()})`),
    ...c.heures.map(
      (h) => `${ecart(h.minutes, formatMinutes(Math.abs(h.minutes)))} (${h.tranche.toLowerCase()})`,
    ),
  ].join(', ')

/** The lines of the added items of a nature, in their order (typed items D28). */
const elements = (nature: string) =>
  (detail.value?.elements ?? []).filter((e) => e.nature === nature)

/** How an added item reaches its amount. */
function origine(e: ElementCalcul): string {
  if (e.jours !== null) {
    const du = `du ${formatDate(e.du!)} au ${formatDate(e.au!)}`
    return `${montant(e.mensuel)} par mois, ${e.jours} / ${detail.value!.base} jours, ${du}`
  }
  if (e.mensuel !== null && e.quantite !== null) {
    const combien = Number(e.quantite).toLocaleString('fr-FR')
    return `${montant(e.mensuel)} par mois, ${combien} / ${detail.value!.base} jours de congé · décompte final`
  }
  if (e.taux !== null) return `${pourcent(e.taux)} de ${montant(e.base)}`
  if (e.quantite !== null) {
    const quantite = Number(e.quantite).toLocaleString('fr-FR')
    return `${quantite} × ${montant(e.taux_unitaire)} · ${e.motif}`
  }
  return e.decompte ? `${e.motif} · décompte final` : e.motif
}

/** The adjustments of a nature, all months together, so that the totals can be followed. */
const rappelsDe = (nature: string) =>
  (detail.value?.rappels ?? [])
    .flatMap((r) => r.lignes)
    .filter((l) => l.nature === nature)
    .reduce((somme, l) => somme + Number(l.montant), 0)

/** On the net pay; null for the employer's share, which is not in it. */
function effet(ligne: Rappel['lignes'][number]): number | null {
  if (ligne.nature === 'cotisation_patronale') return null
  return Number(ligne.montant) * (ligne.nature === 'retenue' ? -1 : 1)
}

const reporte = computed(() => {
  const t = detail.value?.trop_percu
  if (!t) return ''
  if (Number(t.reste) && detail.value!.decompte)
    return `l'agent doit encore ${montant(t.reste)} USD`
  if (Number(t.reste)) return `il restera ${montant(t.reste)} USD à retenir avec la paie suivante`
  return 'soldé avec cette paie'
})

/** Why a loan takes what it does, and what is left (advances and loans D17). */
function etatPret(p: PretCalcul): string {
  const reste = `il reste ${montant(p.reste)} USD`
  if (p.solde) return Number(p.reste) ? `soldé autant que possible, ${reste}` : 'soldé'
  if (p.suspendu) return `retenue suspendue ce mois, ${reste}`
  if (p.reduite) return `au lieu de ${montant(p.du)}, limite du net à payer ; ${reste}`
  return Number(p.reste) ? reste : 'dernière retenue'
}

const avantages = computed(() => {
  const d = detail.value!
  return Number(d.logement) + Number(d.transport)
})

const gains = computed(() => {
  const d = detail.value
  if (!d) return ''
  return [
    'salaire de base',
    'ancienneté',
    d.interims.length ? 'intérim' : '',
    d.heures.length ? 'heures supplémentaires' : '',
    'allocations',
    d.scolarite ? 'scolarité' : '',
    elements('gain').length ? 'autres gains' : '',
    rappelsDe('gain') ? 'rappels' : '',
  ]
    .filter(Boolean)
    .join(' + ')
})

const pourcent = (taux: string) => `${Number(taux).toLocaleString('fr-FR')} %`

/** The past months whose CNSS waits for the next pay (payroll run D19). */
const reportes = computed(() => {
  const mois = detail.value?.rattrapages_reportes ?? []
  if (!mois.length) return ''
  const total = mois.reduce((somme, r) => somme + Number(r.montant), 0)
  const combien = `La CNSS de ${mois.length} mois passé${mois.length > 1 ? 's' : ''}`
  if (detail.value!.decompte)
    return `${combien} (${montant(String(total))} USD) reste due par l'agent : le net ne suffit pas.`
  return `${combien} (${montant(String(total))} USD) attend la paie suivante : le net ne suffit pas.`
})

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

      <Message
        v-if="detail.decompte"
        severity="info"
        :closable="false"
        data-test="calcul-decompte-final"
      >
        Décompte final : dernier jour de service le {{ formatDate(detail.decompte.sortie)
        }}<template v-if="Number(detail.decompte.reste_du)"
          >. L'agent doit encore {{ montant(detail.decompte.reste_du) }} USD après cette
          paie</template
        >.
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

      <section v-if="detail.interims.length" class="periode" data-test="calcul-interims">
        <h3>Intérim</h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Jours d'intérim</th>
              <th scope="col" class="droite">Par mois</th>
              <th scope="col" class="droite">Jours</th>
              <th scope="col" class="droite">Montant (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="i in detail.interims" :key="i.du">
              <td>Du {{ formatDate(i.du) }} au {{ formatDate(i.au) }}</td>
              <td class="droite sy-num">{{ montant(i.mensuel) }}</td>
              <td class="droite sy-num">{{ i.jours }} / {{ detail.base }}</td>
              <td class="droite sy-num">{{ montant(i.montant) }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="detail.heures.length" class="periode" data-test="calcul-heures-detail">
        <h3>
          Heures supplémentaires
          <span class="sy-muted" data-test="calcul-taux-horaire"
            >· {{ tauxHoraire(detail.taux_horaire) }} USD l'heure</span
          >
        </h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Tranche</th>
              <th scope="col" class="droite">Heures</th>
              <th scope="col" class="droite">Majoration</th>
              <th scope="col" class="droite">Montant (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="h in detail.heures" :key="h.tranche">
              <td>{{ h.tranche }}</td>
              <td class="droite sy-num">{{ formatMinutes(h.minutes) }}</td>
              <td class="droite sy-num">+ {{ h.majoration }} %</td>
              <td class="droite sy-num">{{ montant(h.montant) }}</td>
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
        <p
          v-for="(e, n) in elements('gain')"
          :key="`gain-${n}`"
          class="total"
          data-test="calcul-element-gain"
        >
          <span>
            {{ e.libelle }} <span class="sy-muted petit">{{ origine(e) }}</span>
          </span>
          <span class="sy-num">{{ montant(e.montant) }} USD</span>
        </p>
        <p v-if="rappelsDe('gain')" class="total" data-test="calcul-rappels-gain">
          <span>Rappels <span class="sy-muted petit">gains de mois clôturés</span></span>
          <span class="sy-num">{{ signe(rappelsDe('gain')) }} USD</span>
        </p>
        <p class="total" data-test="calcul-brut">
          <span>
            Total brut
            <span class="sy-muted petit">
              {{ gains }}
            </span>
          </span>
          <strong class="sy-num">{{ montant(detail.total_brut) }} USD</strong>
        </p>
        <p class="total">
          <span>Logement et transport</span>
          <span class="sy-num" data-test="calcul-avantages">
            {{ montant(String(avantages)) }} USD
          </span>
        </p>
        <p
          v-for="(e, n) in elements('avantage_legal')"
          :key="`avantage-${n}`"
          class="total"
          data-test="calcul-element-avantage"
        >
          <span>
            {{ e.libelle }} <span class="sy-muted petit">{{ origine(e) }}</span>
          </span>
          <span class="sy-num">{{ montant(e.montant) }} USD</span>
        </p>
        <p v-if="rappelsDe('avantage_legal')" class="total" data-test="calcul-rappels-avantage">
          <span>Rappels <span class="sy-muted petit">avantages de mois clôturés</span></span>
          <span class="sy-num">{{ signe(rappelsDe('avantage_legal')) }} USD</span>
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
            <tr v-for="r in detail.rattrapages" :key="r.mois" data-test="calcul-rattrapage-ligne">
              <td>
                {{ r.libelle }}, {{ nomMois(r.mois) }}
                <div class="sy-muted petit">mois payé avant l'affiliation</div>
              </td>
              <td class="droite sy-num">{{ montant(r.base) }}</td>
              <td class="droite sy-num">{{ pourcent(r.taux) }}</td>
              <td class="droite sy-num">{{ montant(r.montant) }}</td>
            </tr>
            <tr v-for="(d, n) in detail.decisions" :key="n" data-test="calcul-decision">
              <td colspan="2">
                Retenue sur décision
                <div class="sy-muted petit">
                  du {{ formatDate(d.du) }} au {{ formatDate(d.au) }}, {{ jours(d.jours) }} de
                  salaire de base<template v-if="d.reduite">
                    ; réduite pour que le net reste positif</template
                  >
                </div>
              </td>
              <td class="droite sy-num">{{ d.taux }} %</td>
              <td class="droite sy-num">{{ montant(d.montant) }}</td>
            </tr>
            <tr
              v-for="(e, n) in elements('retenue')"
              :key="`retenue-${n}`"
              data-test="calcul-element-retenue"
            >
              <td colspan="3">
                {{ e.libelle }}
                <div class="sy-muted petit">{{ origine(e) }}</div>
              </td>
              <td class="droite sy-num">{{ montant(e.montant) }}</td>
            </tr>
            <tr v-if="rappelsDe('retenue')" data-test="calcul-rappels-retenue">
              <td colspan="3">
                Rappels
                <div class="sy-muted petit">retenues de mois clôturés</div>
              </td>
              <td class="droite sy-num">{{ signe(rappelsDe('retenue')) }}</td>
            </tr>
            <tr v-if="detail.trop_percu" data-test="calcul-trop-percu-detail">
              <td colspan="3">
                Trop-perçu
                <div class="sy-muted petit">{{ reporte }}</div>
              </td>
              <td class="droite sy-num">{{ signe(detail.retenue_trop_percu ?? 0) }}</td>
            </tr>
            <tr v-for="p in detail.prets" :key="`pret-${p.pret}`" data-test="calcul-pret">
              <td colspan="3">
                {{ p.libelle }} de {{ montant(p.total) }} USD
                <div class="sy-muted petit">{{ etatPret(p) }}</div>
              </td>
              <td class="droite sy-num">{{ montant(p.montant) }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="reportes" class="sy-muted petit" data-test="calcul-rattrapage-reporte">
          {{ reportes }}
        </p>
        <p class="total net" data-test="calcul-total-retenues">
          <span>Total des retenues</span>
          <strong class="sy-num">{{ montant(detail.total_retenues) }} USD</strong>
        </p>
        <p class="total" data-test="calcul-net">
          <span>
            Net à payer
            <span class="sy-muted petit"
              >total brut + logement + transport<template v-if="elements('avantage_legal').length">
                + autres avantages</template
              ><template v-if="rappelsDe('avantage_legal')"> + rappels</template> − retenues</span
            >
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

      <section v-if="detail.patronales.length || elements('cotisation_patronale').length">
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
        <p
          v-for="(e, n) in elements('cotisation_patronale')"
          :key="`patronale-${n}`"
          class="total"
          data-test="calcul-element-patronale"
        >
          <span>
            {{ e.libelle }} <span class="sy-muted petit">{{ origine(e) }}</span>
          </span>
          <span v-if="e.montant !== null" class="sy-num">{{ montant(e.montant) }} USD</span>
          <span v-else class="sy-muted">montant à renseigner</span>
        </p>
      </section>

      <section
        v-for="r in detail.rappels"
        :key="r.mois"
        class="periode"
        data-test="calcul-rappel-mois"
      >
        <h3>
          Rappel, {{ nomMois(r.mois) }}
          <span class="sy-muted">· {{ signe(r.net) }} USD sur le net</span>
        </h3>
        <ul class="absences causes">
          <li v-for="c in r.causes" :key="c.code">
            {{ c.detail }}
            <span v-if="c.anomalie" class="sy-muted">(à justifier dans « État de contrôle »)</span>
          </li>
        </ul>
        <table>
          <thead>
            <tr>
              <th scope="col">Rubrique</th>
              <th scope="col" class="droite">Sur le net (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="l in r.lignes"
              :key="`${l.code}-${l.nature}`"
              data-test="calcul-rappel-ligne"
            >
              <td>
                {{ l.libelle }}
                <div v-if="l.en_attente" class="sy-muted petit">
                  retenue quand l'agent aura son numéro CNSS, {{ pourcent(l.taux!) }} de
                  {{ montant(l.base) }}
                </div>
                <div v-else-if="l.taux" class="sy-muted petit">
                  {{ pourcent(l.taux) }} de {{ montant(l.base) }}
                </div>
                <div v-if="effet(l) === null" class="sy-muted petit">
                  {{ signe(l.montant) }} à la charge de l'ARPTC
                </div>
              </td>
              <td class="droite sy-num">{{ effet(l) === null ? '—' : signe(effet(l)!) }}</td>
            </tr>
          </tbody>
        </table>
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

      <section v-if="detail.corrections.length">
        <h3>
          Corrections du relevé pour des mois passés<template v-if="!detail.rappels"
            >, pas payées avec ce mois</template
          >
        </h3>
        <ul class="absences">
          <li v-for="c in detail.corrections" :key="c.mois" data-test="calcul-correction">
            {{ nomMois(c.mois) }} : {{ correction(c) }}
          </li>
        </ul>
      </section>
      <BulletinButton v-if="enregistre && agent" :mois="mois" :agent="agent" libelle />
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

.causes {
  margin-bottom: var(--sy-space-2);
}

.petit {
  font-size: 0.8rem;
}
</style>
