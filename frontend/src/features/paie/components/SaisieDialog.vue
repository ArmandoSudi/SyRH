<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { searchAgents, type AgentResume } from '@/features/agents/api/agents'
import { agentLibelle } from '@/features/agents/components/documents'
import { montant } from '@/features/paie/api/calcul'
import { NATURES, libelleDe } from '@/features/paie/api/rubriques'
import {
  ajouterSaisie,
  corrigerSaisie,
  type RubriqueSaisie,
  type SaisiePaie,
} from '@/features/paie/api/saisies'
import { nomMois } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

// One entry for several agents, saved together or not at all, or the correction of one, whose
// agent and item stay (typed items D12, D13, D17). The server checks every rule.
const props = defineProps<{
  mois: string
  rubriques: RubriqueSaisie[]
  /** The entry being corrected, or null to add. */
  saisie: SaisiePaie | null
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [nombre: number] }>()

const form = reactive({
  rubrique: null as number | null,
  agents: [] as AgentResume[],
  montant: null as number | null,
  quantite: null as number | null,
  taux_unitaire: null as number | null,
  motif: '',
})
const suggestions = ref<AgentResume[]>([])
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const nombre = (valeur: string | null | undefined) => (valeur ? Number(valeur) : null)

watch(
  visible,
  (open) => {
    if (!open) return
    const s = props.saisie
    form.rubrique = s?.rubrique ?? null
    form.agents = []
    form.montant = nombre(s?.montant)
    form.quantite = nombre(s?.quantite)
    form.taux_unitaire = nombre(s?.taux_unitaire)
    form.motif = s?.motif ?? ''
    errors.value = {}
    general.value = null
  },
  { immediate: true },
)

const options = computed(() =>
  props.rubriques.map((r) => ({
    id: r.id,
    libelle: `${r.libelle} (${libelleDe(NATURES, r.nature).toLowerCase()})`,
  })),
)
const mode = computed(
  () =>
    props.saisie?.mode_calcul ??
    props.rubriques.find((r) => r.id === form.rubrique)?.mode_calcul ??
    null,
)

/** Rounded to the cent as the server does. */
const total = computed(() =>
  form.quantite === null || form.taux_unitaire === null
    ? null
    : String(
        Math.round((Math.round(form.quantite * 100) * Math.round(form.taux_unitaire * 100)) / 100) /
          100,
      ),
)

let recherche = 0
async function complete(event: AutoCompleteCompleteEvent) {
  const call = ++recherche
  try {
    const page = await searchAgents({ q: event.query, taille: 20 })
    if (call !== recherche) return
    const choisis = new Set(form.agents.map((a) => a.id))
    suggestions.value = page.results.filter((a) => !choisis.has(a.id))
  } catch {
    if (call === recherche) suggestions.value = []
  }
}

async function enregistrer() {
  if (sending.value) return
  sending.value = true
  errors.value = {}
  general.value = null
  const quantite = mode.value === 'quantite_taux'
  const valeurs = {
    montant: quantite ? null : form.montant,
    quantite: quantite ? form.quantite : null,
    taux_unitaire: quantite ? form.taux_unitaire : null,
    motif: form.motif.trim(),
  }
  try {
    let faites = 1
    if (props.saisie) {
      await corrigerSaisie(props.saisie.id, valeurs)
    } else {
      const agents = form.agents.map((a) => a.id)
      faites = (
        await ajouterSaisie({ mois: props.mois, rubrique: form.rubrique, agents, ...valeurs })
      ).saisies
    }
    visible.value = false
    emit('enregistre', faites)
  } catch (e) {
    if (e instanceof ApiError) {
      errors.value = e.fieldErrors
      general.value =
        messagesHorsChamps(e).join(' ') || (Object.keys(e.fieldErrors).length ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

const erreur = (champ: string) => errors.value[champ] ?? []
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="saisie ? 'Corriger la saisie' : 'Ajouter un élément'"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="saisie-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="saisie-refus">
        {{ general }}
      </Message>
      <p class="intro">
        Paie de <strong>{{ nomMois(mois) }}</strong
        ><template v-if="saisie">
          : {{ saisie.rubrique_libelle }}, {{ saisie.agent_nom }}
          <span class="sy-num">({{ saisie.matricule }})</span></template
        >
      </p>

      <template v-if="!saisie">
        <div class="champ">
          <label for="saisie-rubrique">Rubrique</label>
          <Select
            v-model="form.rubrique"
            input-id="saisie-rubrique"
            :options="options"
            option-label="libelle"
            option-value="id"
            placeholder="Choisir une rubrique"
            empty-message="Aucune rubrique ne se saisit ce mois."
            :invalid="Boolean(erreur('rubrique').length)"
            data-test="saisie-rubrique"
          />
          <small v-for="m in erreur('rubrique')" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="saisie-agents">Agents</label>
          <AutoComplete
            v-model="form.agents"
            input-id="saisie-agents"
            multiple
            fluid
            :suggestions="suggestions"
            :option-label="agentLibelle"
            :placeholder="form.agents.length ? undefined : 'Matricule ou nom'"
            :invalid="Boolean(erreur('agents').length)"
            data-test="saisie-agents"
            @complete="complete"
          />
          <small v-for="m in erreur('agents')" :key="m" class="erreur" data-test="erreur-agents">
            {{ m }}
          </small>
          <small v-if="form.agents.length > 1" class="sy-muted" data-test="saisie-plusieurs">
            Les mêmes valeurs pour les {{ form.agents.length }} agents.
          </small>
        </div>
      </template>

      <div v-if="mode === 'quantite_taux'" class="deux">
        <div class="champ">
          <label for="saisie-quantite">Quantité</label>
          <InputNumber
            v-model="form.quantite"
            input-id="saisie-quantite"
            :max-fraction-digits="2"
            locale="fr-FR"
            :invalid="Boolean(erreur('quantite').length)"
            data-test="saisie-quantite"
          />
          <small v-for="m in erreur('quantite')" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="saisie-taux">Taux unitaire (USD)</label>
          <InputNumber
            v-model="form.taux_unitaire"
            input-id="saisie-taux"
            :max-fraction-digits="2"
            locale="fr-FR"
            :invalid="Boolean(erreur('taux_unitaire').length)"
            data-test="saisie-taux"
          />
          <small v-for="m in erreur('taux_unitaire')" :key="m" class="erreur">{{ m }}</small>
        </div>
        <p v-if="total !== null" class="sy-muted large" data-test="saisie-total">
          Soit <span class="sy-num">{{ montant(total) }} USD</span> par agent.
        </p>
      </div>
      <div v-else-if="mode" class="champ">
        <label for="saisie-montant">Montant (USD)</label>
        <InputNumber
          v-model="form.montant"
          input-id="saisie-montant"
          :max-fraction-digits="2"
          locale="fr-FR"
          :invalid="Boolean(erreur('montant').length)"
          data-test="saisie-montant"
        />
        <small v-for="m in erreur('montant')" :key="m" class="erreur">{{ m }}</small>
      </div>

      <div class="champ">
        <label for="saisie-motif">Motif</label>
        <InputText
          id="saisie-motif"
          v-model="form.motif"
          maxlength="255"
          placeholder="La décision ou la raison"
          :invalid="Boolean(erreur('motif').length)"
          data-test="saisie-motif"
        />
        <small v-for="m in erreur('motif')" :key="m" class="erreur">{{ m }}</small>
      </div>
      <p class="sy-muted note">
        Le montant est payé ou retenu en entier, même pour un mois incomplet.
      </p>

      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="saisie-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}

.champ {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  min-width: 0;
}

.deux {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(12rem, 100%), 1fr));
  gap: var(--sy-space-3);
}

.large {
  grid-column: 1 / -1;
}

.note {
  font-size: 0.85rem;
}

.erreur {
  color: var(--sy-danger);
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}
</style>
