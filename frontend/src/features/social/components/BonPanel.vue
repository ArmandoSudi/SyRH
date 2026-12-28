<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'

import { imprimerBon, type Bon, type BonDetail } from '@/features/social/api/bons'
import { formatDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

import SortBon from './SortBon.vue'
import StatutBon from './StatutBon.vue'
import { useEnvoi } from '@/shared/forms/useEnvoi'

// All that a voucher carries, where an emergency stands (care vouchers D26), and its prints once
// read (voucher printing D13), with what became of it (voucher lifecycle D14). `actions` is off
// where the voucher is only compared with a paper.
const props = defineProps<{ bon: Bon | BonDetail; peutImprimer?: boolean; actions?: boolean }>()
const emit = defineEmits<{ corriger: []; imprime: []; change: [texte: string] }>()

const lu = computed(() => ('impressions' in props.bon ? props.bon : null))
const impressions = computed(() => lu.value?.impressions ?? null)
const statut = computed(() => props.bon.validation?.statut ?? 'validee')
const imprimable = computed(
  () =>
    props.peutImprimer &&
    impressions.value !== null &&
    statut.value === 'validee' &&
    props.bon.statut !== 'annule',
)
const nomImpression = (rang: number) => (rang === 1 ? 'Original' : `Duplicata n° ${rang - 1}`)

const { errors, general, sending, effacer, envoyer } = useEnvoi()
const refus = computed(() =>
  [general.value, ...Object.values(errors.value).flat()].filter(Boolean).join(' '),
)
const avertir = ref(false)
watch(
  () => props.bon.id,
  () => {
    effacer()
    avertir.value = false
  },
)
const pied = ref<HTMLElement | null>(null)
async function demander() {
  if (!impressions.value?.length) return imprimer()
  avertir.value = true
  await nextTick()
  // The panel may be longer than the screen.
  pied.value?.scrollIntoView?.({ block: 'nearest' })
}
async function imprimer() {
  const id = props.bon.id
  avertir.value = false
  if (await envoyer(async () => telecharger(await imprimerBon(id)))) emit('imprime')
}

const lignes = computed(() => {
  const b = props.bon
  return [
    ['Bénéficiaire', b.beneficiaire_nom],
    ['Lien avec l’agent', b.lien_libelle],
    ['Date de naissance', formatDate(b.beneficiaire_naissance)],
    ['Agent', `${b.agent_nom} (${b.agent_matricule})`],
    ['Prestataire', b.prestataire_nom],
    ['Type de soin', b.type_soin_nom],
    ...(b.urgence
      ? [
          ['Jour des soins', formatDate(b.date_soins)],
          ['Motif de l’urgence', b.motif],
          ['Enregistré le', formatDate(b.date_emission)],
        ]
      : [
          ['Émis le', formatDate(b.date_emission)],
          ['Valable jusqu’au', formatDate(b.date_fin)],
        ]),
    [b.urgence ? 'Enregistré par' : 'Émis par', b.emetteur],
    ...(lu.value?.utilisation ? [['Utilisé le', formatDate(lu.value.utilisation.date_soins)]] : []),
  ]
})
</script>

<template>
  <div class="fiche" data-test="bon-fiche">
    <StatutBon :bon="bon" />
    <Message
      v-if="bon.validation && bon.validation.statut !== 'validee'"
      :severity="bon.validation.statut === 'rejetee' ? 'error' : 'info'"
      :closable="false"
      data-test="bon-attente"
    >
      <template v-if="bon.validation.statut === 'rejetee'">
        Rejeté : « {{ bon.validation.dernier_motif }} »
      </template>
      <template v-else>Ce bon ne compte pas tant qu'il n'est pas validé.</template>
    </Message>
    <Message v-if="lu?.annulation" severity="error" :closable="false" data-test="bon-annule">
      Annulé le {{ formatDate(lu.annulation.le.slice(0, 10))
      }}<template v-if="lu.annulation.par"> par {{ lu.annulation.par }}</template> : «
      {{ lu.annulation.motif }} »
    </Message>
    <Message v-if="lu?.a_revoir" severity="warn" :closable="false" data-test="bon-a-revoir">
      Le droit a pris fin depuis l'émission. {{ lu.a_revoir }} Annulez le bon s'il ne doit plus
      servir.
    </Message>
    <dl>
      <div v-for="[libelle, valeur] in lignes" :key="libelle!">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd>{{ valeur || '—' }}</dd>
      </div>
    </dl>
    <section v-if="impressions" class="impressions" data-test="bon-impressions">
      <h3>Impressions</h3>
      <p v-if="!impressions.length" class="sy-muted">Jamais imprimé.</p>
      <ul v-else>
        <li v-for="i in impressions" :key="i.rang">
          {{ nomImpression(i.rang) }}
          <span class="sy-muted">
            le
            {{ new Date(i.le).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
            }}<template v-if="i.par"> par {{ i.par }}</template>
          </span>
        </li>
      </ul>
    </section>
    <div v-if="imprimable" ref="pied" class="pied">
      <Message v-if="refus" severity="error" :closable="false" data-test="bon-impression-refus">
        {{ refus }}
      </Message>
      <Message v-if="avertir" severity="warn" :closable="false" data-test="bon-avertir">
        <p>
          Ce bon a déjà été imprimé. La nouvelle copie portera la mention « Duplicata n°
          {{ impressions!.length }} ».
        </p>
        <div class="choix">
          <Button
            label="Imprimer le duplicata"
            size="small"
            data-test="bon-duplicata"
            @click="imprimer"
          />
          <Button label="Annuler" size="small" severity="secondary" text @click="avertir = false" />
        </div>
      </Message>
      <Button
        v-else
        :label="impressions!.length ? 'Réimprimer' : 'Imprimer'"
        icon="pi pi-print"
        :severity="impressions!.length ? 'secondary' : undefined"
        :outlined="impressions!.length > 0"
        :loading="sending"
        data-test="bon-imprimer"
        @click="demander"
      />
    </div>
    <SortBon v-if="actions && lu" :bon="lu" @change="$emit('change', $event)" />
    <Button
      v-if="bon.validation?.peut_corriger"
      label="Corriger et soumettre"
      icon="pi pi-pencil"
      data-test="bon-corriger"
      @click="$emit('corriger')"
    />
  </div>
</template>

<style scoped>
.fiche {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sy-space-4);
}

dl {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
  margin: 0;
}

dt {
  font-size: 0.85rem;
}

.impressions h3 {
  margin: 0 0 var(--sy-space-1);
  font-size: 1rem;
}

.impressions p,
.impressions ul {
  margin: 0;
}

.impressions ul {
  padding-left: var(--sy-space-4);
}

.pied {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sy-space-3);
}

.choix {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-2);
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
