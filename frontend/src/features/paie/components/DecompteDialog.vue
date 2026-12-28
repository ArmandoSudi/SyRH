<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  corrigerDecompte,
  estimerDecompte,
  retirerDecompte,
  saisirDecompte,
  type Estimation,
  type RubriqueSaisie,
  type Sortant,
  type ValeursDecompte,
} from '@/features/paie/api/decomptes'
import PaieDecompte from '@/features/paie/components/PaieDecompte.vue'
import { usePretForm } from '@/features/paie/components/usePretForm'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

// The final settlement of an agent who left, or the correction of a rejected one, submitted on
// saving, with the pay it gives (final settlement D1 to D4, D17). The server checks every rule.
const props = defineProps<{ sortant: Sortant | null; rubriques: RubriqueSaisie[] }>()
const emit = defineEmits<{ close: []; fait: [texte: string] }>()

interface Ligne {
  cle: number
  rubrique: number | null
  montant: number | null
  motif: string
}
const form = reactive({ jours: null as number | null, motif: '', lignes: [] as Ligne[] })
let cle = 0
const { erreur, general, sending, reset, envoyer } = usePretForm()

const estimation = ref<Estimation | null>(null)
const estimant = ref(false)
const echec = ref<string | null>(null)
let demande = 0
let minuterie: ReturnType<typeof setTimeout> | undefined

const ligne = (): Ligne => ({ cle: (cle += 1), rubrique: null, montant: null, motif: '' })
const aCorriger = computed(() => (props.sortant?.etat === 'rejete' ? props.sortant : null))
const choix = computed(() =>
  props.rubriques.map((r) => ({
    id: r.id,
    libelle: `${r.libelle}${r.nature === 'retenue' ? ' (retenue)' : ''}`,
  })),
)
const propose = computed(() => estimation.value?.proposition ?? null)
const differe = computed(
  () => propose.value !== null && form.jours !== null && form.jours !== propose.value.jours,
)
const completes = computed(() => form.lignes.every((l) => l.rubrique !== null && l.montant))
const jours = (n: number) => `${n.toLocaleString('fr-FR')} jour${Math.abs(n) >= 2 ? 's' : ''}`

const valeurs = (): ValeursDecompte => ({
  jours_conge: form.jours,
  motif_conge: form.motif.trim(),
  lignes: form.lignes.map(({ rubrique, montant, motif }) => ({
    rubrique,
    montant,
    motif: motif.trim(),
  })),
})

/** The last answer asked for wins; a form half filled keeps the last estimate. */
async function estimer(data?: ValeursDecompte) {
  const agent = props.sortant!.agent
  const numero = (demande += 1)
  estimant.value = true
  try {
    const lue = await estimerDecompte(agent, data)
    if (numero !== demande) return
    estimation.value = lue
    echec.value = null
    form.jours ??= lue.proposition.jours
  } catch (e) {
    if (numero === demande) echec.value = messagesErreur(e).join(' ')
  } finally {
    if (numero === demande) estimant.value = false
  }
}

watch(
  () => props.sortant,
  (sortant) => {
    clearTimeout(minuterie)
    demande += 1
    if (!sortant) return
    const d = aCorriger.value?.decompte
    form.jours = d?.jours_conge ?? null
    form.motif = d?.motif_conge ?? ''
    form.lignes = (d?.lignes ?? []).map((l) => ({
      cle: (cle += 1),
      rubrique: l.rubrique,
      montant: Number(l.montant),
      motif: l.motif,
    }))
    estimation.value = null
    echec.value = null
    reset()
    void estimer(d ? valeurs() : undefined)
  },
  { immediate: true },
)

const chiffres = computed(() =>
  JSON.stringify([form.jours, form.lignes.map((l) => [l.rubrique, l.montant])]),
)
watch(chiffres, (_, avant) => {
  clearTimeout(minuterie)
  // The days proposed, just filled in, are already estimated.
  const rempli = JSON.parse(avant)[0] === null && !form.lignes.length && !differe.value
  if (!props.sortant || form.jours === null || !completes.value || rempli) return
  minuterie = setTimeout(() => void estimer(valeurs()), 400)
})

async function enregistrer() {
  const { sortant } = props
  if (!sortant) return
  const ok = await envoyer(() =>
    aCorriger.value
      ? corrigerDecompte(sortant.id!, valeurs())
      : saisirDecompte({ agent: sortant.agent, ...valeurs() }),
  )
  if (ok) emit('fait', 'Décompte final soumis à la validation')
}

async function retirer() {
  if (await envoyer(() => retirerDecompte(props.sortant!.id!))) emit('fait', 'Saisie retirée')
}
</script>

<template>
  <Dialog
    :visible="sortant !== null"
    modal
    :header="sortant ? `Décompte final — ${sortant.agent_nom}` : ''"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '768px': '94vw' }"
    data-test="decompte-dialog"
    @update:visible="emit('close')"
  >
    <form v-if="sortant" class="sy-form-pret" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="decompte-refus">
        {{ general }}
      </Message>
      <p>
        <span class="sy-num">{{ sortant.matricule }}</span> · dernier jour de service le
        {{ formatDate(sortant.sortie.date) }} · {{ sortant.sortie.motif }}
      </p>
      <Message v-if="aCorriger?.decompte?.motif_rejet" severity="warn" :closable="false">
        Rejeté : « {{ aCorriger.decompte.motif_rejet }} »
      </Message>
      <Message v-if="sortant.sortie.deces" severity="info" :closable="false">
        Agent décédé : cette paie n'ira pas dans l'ordre de virement, elle est à payer aux ayants
        droit.
      </Message>
      <small v-for="m in erreur('agent')" :key="m" class="erreur">{{ m }}</small>

      <div class="champ">
        <label for="decompte-jours">Jours de congé à payer</label>
        <InputNumber
          v-model="form.jours"
          input-id="decompte-jours"
          :min-fraction-digits="0"
          :max-fraction-digits="1"
          locale="fr-FR"
          class="jours"
          :invalid="Boolean(erreur('jours_conge').length)"
          data-test="decompte-jours"
        />
        <small v-if="propose" class="sy-muted note" data-test="decompte-propose">
          <template v-if="propose.solde === null">Aucun solde de congé n'est connu.</template>
          <template v-else>Solde au dernier jour de service : {{ jours(propose.solde) }}.</template>
          <template v-if="propose.deja_payes">
            Déjà payés : {{ jours(propose.deja_payes) }}.</template
          >
          <template v-if="differe"> Proposé : {{ jours(propose.jours) }}.</template>
        </small>
        <small v-for="m in erreur('jours_conge')" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div v-if="differe || erreur('motif_conge').length" class="champ">
        <label for="decompte-motif">Pourquoi un autre nombre de jours</label>
        <InputText
          id="decompte-motif"
          v-model="form.motif"
          maxlength="255"
          :invalid="Boolean(erreur('motif_conge').length)"
          data-test="decompte-motif"
        />
        <small v-for="m in erreur('motif_conge')" :key="m" class="erreur">{{ m }}</small>
      </div>

      <fieldset>
        <legend>Indemnités et autres montants</legend>
        <div
          v-for="(l, n) in form.lignes"
          :key="l.cle"
          class="ligne"
          data-test="decompte-form-ligne"
        >
          <div class="champ">
            <label :for="`decompte-rubrique-${l.cle}`">Rubrique</label>
            <Select
              v-model="l.rubrique"
              :input-id="`decompte-rubrique-${l.cle}`"
              :options="choix"
              option-label="libelle"
              option-value="id"
              placeholder="Choisir"
              fluid
              :invalid="Boolean(erreur(`lignes.${n}.rubrique`).length)"
              data-test="decompte-rubrique"
            />
            <small v-for="m in erreur(`lignes.${n}.rubrique`)" :key="m" class="erreur">{{
              m
            }}</small>
          </div>
          <div class="champ">
            <label :for="`decompte-montant-${l.cle}`">Montant (USD)</label>
            <InputNumber
              v-model="l.montant"
              :input-id="`decompte-montant-${l.cle}`"
              :max-fraction-digits="2"
              locale="fr-FR"
              fluid
              :invalid="Boolean(erreur(`lignes.${n}.montant`).length)"
              data-test="decompte-montant"
            />
            <small v-for="m in erreur(`lignes.${n}.montant`)" :key="m" class="erreur">{{
              m
            }}</small>
          </div>
          <div class="champ large">
            <label :for="`decompte-raison-${l.cle}`">Motif</label>
            <InputText
              :id="`decompte-raison-${l.cle}`"
              v-model="l.motif"
              maxlength="255"
              placeholder="La décision ou la raison"
              :invalid="Boolean(erreur(`lignes.${n}.motif`).length)"
              data-test="decompte-raison"
            />
            <small v-for="m in erreur(`lignes.${n}.motif`)" :key="m" class="erreur">{{ m }}</small>
          </div>
          <Button
            type="button"
            icon="pi pi-trash"
            severity="secondary"
            text
            aria-label="Enlever cette ligne"
            data-test="decompte-enlever"
            @click="form.lignes.splice(n, 1)"
          />
        </div>
        <small v-for="m in erreur('lignes')" :key="m" class="erreur" data-test="decompte-lignes">{{
          m
        }}</small>
        <div>
          <Button
            type="button"
            label="Ajouter une ligne"
            icon="pi pi-plus"
            size="small"
            severity="secondary"
            outlined
            data-test="decompte-ajouter"
            @click="form.lignes.push(ligne())"
          />
        </div>
      </fieldset>

      <Message v-if="echec" severity="warn" :closable="false" data-test="decompte-echec">
        L'estimation n'a pas pu être faite : {{ echec }}
      </Message>
      <PaieDecompte
        v-else-if="estimation?.paie"
        :paie="estimation.paie"
        :class="{ attente: estimant || !completes }"
      />
      <p v-else-if="estimant" class="sy-muted">Estimation en cours…</p>
      <p class="sy-muted note">
        Votre supérieur valide avant tout paiement. SyRH retient ce que l'agent doit encore, prêts
        compris, sans descendre sous un net à payer de zéro.
      </p>

      <div class="actions">
        <Button
          v-if="aCorriger"
          type="button"
          label="Retirer la saisie"
          icon="pi pi-trash"
          severity="danger"
          text
          :disabled="sending"
          class="retirer"
          data-test="decompte-retirer"
          @click="retirer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="emit('close')" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          type="submit"
          :loading="sending"
          data-test="decompte-soumettre"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="./pret-form.css"></style>
<style scoped>
.jours {
  max-width: 10rem;
}

fieldset {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  margin-bottom: var(--sy-space-2);
  padding: 0;
  font-weight: 600;
}

.ligne {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) auto;
  gap: var(--sy-space-2);
  align-items: end;
  padding-bottom: var(--sy-space-3);
  border-bottom: 1px solid var(--sy-border);
}

.ligne .large {
  grid-column: 1 / 3;
  grid-row: 2;
}

.attente {
  opacity: 0.6;
}

@media (width <= 480px) {
  .ligne {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .ligne .champ {
    grid-column: 1;
    grid-row: auto;
  }
}
</style>
