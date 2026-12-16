<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import SelectButton from 'primevue/selectbutton'

import { montant } from '@/features/paie/api/calcul'
import {
  corrigerPret,
  retirerPret,
  saisirPret,
  type NaturePret,
  type Pret,
  type Prets,
} from '@/features/paie/api/prets'
import { usePretForm } from '@/features/paie/components/usePretForm'
import { deMois, decalerMois, localDate, nomMois, parseDate } from '@/shared/utils/dates'

// A loan or an advance, or the correction of a rejected one, submitted on saving (advances and
// loans D1 to D6). The server checks every rule.
const props = defineProps<{
  donnees: Prets
  /** The rejected entry being corrected, or null to add. */
  pret: Pret | null
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const NATURES: { value: NaturePret; label: string }[] = [
  { value: 'pret', label: 'Prêt' },
  { value: 'avance', label: 'Avance sur salaire' },
]
const form = reactive({
  agent: null as number | null,
  nature: 'pret' as NaturePret,
  montant: null as number | null,
  premier: null as Date | null,
  mois: null as number | null,
  motif: '',
})
const { erreur, general, sending, reset, envoyer } = usePretForm()

watch(
  visible,
  (open) => {
    if (!open) return
    const p = props.pret
    form.agent = p?.agent ?? null
    form.nature = p?.nature ?? 'pret'
    form.montant = p ? Number(p.montant) : null
    form.premier = parseDate(`${p?.premier_mois ?? props.donnees.prochain_mois}-01`)
    form.mois = p?.nombre_mois ?? null
    form.motif = p?.motif ?? ''
    reset()
  },
  { immediate: true },
)

const agents = computed(() =>
  props.donnees.agents.map((a) => ({ id: a.id, libelle: `${a.nom} (${a.matricule})` })),
)
const choisi = computed(() => props.donnees.agents.find((a) => a.id === form.agent))
const premierMois = computed(() => (form.premier ? localDate(form.premier).slice(0, 7) : null))

/** Rounded up to the cent, as the server does (D4). */
const mensualite = computed(() =>
  form.montant && form.mois && form.mois > 0
    ? Math.ceil(Math.round(form.montant * 100) / form.mois) / 100
    : null,
)
const dernier = computed(() =>
  premierMois.value && form.mois && form.mois > 0 && form.mois <= 120
    ? decalerMois(premierMois.value, form.mois - 1)
    : null,
)
/** What the agent's other loans already take each month. */
const autres = computed(() =>
  props.donnees.prets
    .filter((p) => p.agent === form.agent && ['a_venir', 'en_cours', 'suspendu'].includes(p.etat))
    .reduce((somme, p) => somme + Number(p.mensualite), 0),
)

async function enregistrer() {
  const data = {
    nature: form.nature,
    montant: form.montant,
    premier_mois: premierMois.value,
    nombre_mois: form.mois,
    motif: form.motif.trim(),
  }
  const { pret } = props
  const ok = await envoyer(() =>
    pret ? corrigerPret(pret.id, data) : saisirPret({ agent: form.agent, ...data }),
  )
  if (ok)
    finir(form.nature === 'pret' ? 'Prêt soumis à la validation' : 'Avance soumise à la validation')
}

async function retirer() {
  if (await envoyer(() => retirerPret(props.pret!.id))) finir('Saisie retirée')
}

function finir(texte: string) {
  visible.value = false
  emit('fait', texte)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="pret ? 'Corriger la saisie rejetée' : 'Nouveau prêt ou avance'"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="pret-dialog"
  >
    <form class="sy-form-pret" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="pret-refus">
        {{ general }}
      </Message>
      <template v-if="pret">
        <p>
          {{ pret.agent_nom }} <span class="sy-num">({{ pret.matricule }})</span>
        </p>
        <Message v-if="pret.motif_rejet" severity="warn" :closable="false">
          Rejeté : « {{ pret.motif_rejet }} »
        </Message>
      </template>
      <div v-else class="champ">
        <label for="pret-agent">Agent</label>
        <Select
          v-model="form.agent"
          input-id="pret-agent"
          :options="agents"
          option-label="libelle"
          option-value="id"
          filter
          placeholder="Choisir un agent"
          :invalid="Boolean(erreur('agent').length)"
          data-test="pret-agent"
        />
      </div>
      <small v-for="m in erreur('agent')" :key="m" class="erreur">{{ m }}</small>
      <p v-if="choisi?.dernier_net" class="sy-muted note" data-test="pret-dernier-net">
        Net à payer {{ deMois(choisi.dernier_net.mois) }} :
        <span class="sy-num">{{ montant(choisi.dernier_net.net) }} USD</span
        ><template v-if="autres">
          ; ses autres prêts et avances retiennent
          <span class="sy-num">{{ montant(autres) }} USD</span> par mois</template
        >.
      </p>

      <div class="champ">
        <span id="pret-nature">Nature</span>
        <SelectButton
          v-model="form.nature"
          :options="NATURES"
          option-label="label"
          option-value="value"
          :allow-empty="false"
          aria-labelledby="pret-nature"
          data-test="pret-nature"
        />
        <small v-for="m in erreur('nature')" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="colonnes">
        <div class="champ">
          <label for="pret-montant">Montant (USD)</label>
          <InputNumber
            v-model="form.montant"
            input-id="pret-montant"
            :max-fraction-digits="2"
            locale="fr-FR"
            fluid
            :invalid="Boolean(erreur('montant').length)"
            data-test="pret-montant"
          />
          <small v-for="m in erreur('montant')" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="pret-mois">Nombre de mois</label>
          <InputNumber
            v-model="form.mois"
            input-id="pret-mois"
            :max-fraction-digits="0"
            locale="fr-FR"
            fluid
            :invalid="Boolean(erreur('nombre_mois').length)"
            data-test="pret-mois"
          />
          <small v-for="m in erreur('nombre_mois')" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="pret-premier">Premier mois retenu</label>
          <DatePicker
            v-model="form.premier"
            input-id="pret-premier"
            view="month"
            date-format="mm/yy"
            show-icon
            icon-display="input"
            fluid
            :invalid="Boolean(erreur('premier_mois').length)"
            data-test="pret-premier"
          />
          <small v-for="m in erreur('premier_mois')" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <p v-if="mensualite !== null" data-test="pret-mensualite">
        <strong class="sy-num">{{ montant(mensualite) }} USD</strong> par mois<template
          v-if="dernier"
          >, jusqu'à {{ nomMois(dernier) }}</template
        >.
      </p>
      <div class="champ">
        <label for="pret-motif">Motif</label>
        <InputText
          id="pret-motif"
          v-model="form.motif"
          maxlength="255"
          placeholder="La décision ou la raison"
          :invalid="Boolean(erreur('motif').length)"
          data-test="pret-motif"
        />
        <small v-for="m in erreur('motif')" :key="m" class="erreur">{{ m }}</small>
      </div>
      <p class="sy-muted note">
        Votre supérieur valide avant toute retenue. Pour un prêt déjà commencé, saisissez ce qui
        reste à rembourser. SyRH retient la mensualité sans descendre sous un net à payer de zéro.
      </p>

      <div class="actions">
        <Button
          v-if="pret"
          type="button"
          label="Retirer la saisie"
          icon="pi pi-trash"
          severity="danger"
          text
          :disabled="sending"
          class="retirer"
          data-test="pret-retirer"
          @click="retirer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          type="submit"
          :loading="sending"
          data-test="pret-soumettre"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="./pret-form.css"></style>
