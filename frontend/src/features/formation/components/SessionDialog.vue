<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import ToggleSwitch from 'primevue/toggleswitch'

import {
  fetchFormations,
  fetchOrganismes,
  type Formation,
  type Organisme,
} from '@/features/formation/api/catalogue'
import { enregistrerSession, type Session } from '@/features/formation/api/sessions'
import { messagesErreur } from '@/features/validations/components/statuts'
import { useEnvoi } from '@/shared/forms/useEnvoi'
import { localDate, parseDate } from '@/shared/utils/dates'

/** A session, new or corrected (training sessions D1 to D3). */
const props = defineProps<{ session: Session | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [id: number] }>()

const formations = ref<Formation[]>([])
const organismes = ref<Organisme[]>([])
const form = reactive({
  formation: null as number | null,
  organisme: null as number | null,
  a_distance: false,
  ville: '',
  pays: '',
  debut: null as Date | null,
  fin: null as Date | null,
  heures: null as number | null,
  cout: null as number | null,
  devise: 'USD' as 'USD' | 'CDF',
  taux: null as number | null,
  places: null as number | null,
})
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, async (ouvert) => {
  if (!ouvert) return
  effacer()
  const s = props.session
  Object.assign(form, {
    formation: s?.formation ?? null,
    organisme: s?.organisme ?? null,
    a_distance: s?.a_distance ?? false,
    ville: s?.ville ?? '',
    pays: s?.pays ?? '',
    debut: parseDate(s?.date_debut ?? null),
    fin: parseDate(s?.date_fin ?? null),
    heures: s?.heures ?? null,
    cout: s?.cout ? Number(s.cout) : null,
    devise: s?.devise ?? 'USD',
    taux: s?.taux ? Number(s.taux) : null,
    places: s?.places ?? null,
  })
  try {
    ;[formations.value, organismes.value] = await Promise.all([
      fetchFormations(),
      fetchOrganismes(),
    ])
  } catch (e) {
    general.value = messagesErreur(e).join(' ')
  }
})

/** Those of the catalogue, and the one already chosen (training catalogue D5). */
const auCatalogue = <T extends { id: number; actif: boolean }>(rows: T[], choisi?: number) =>
  rows.filter((r) => r.actif || r.id === choisi)
const choixFormations = computed(() => auCatalogue(formations.value, props.session?.formation))
const choixOrganismes = computed(() => auCatalogue(organismes.value, props.session?.organisme))

function choisirFormation(id: number | null) {
  const duree = formations.value.find((f) => f.id === id)?.duree_heures
  if (duree && !form.heures) form.heures = duree
}
function choisirOrganisme(id: number | null) {
  const o = organismes.value.find((x) => x.id === id)
  if (o && !props.session) Object.assign(form, { ville: o.ville, pays: o.pays })
}

async function enregistrer() {
  let id = 0
  const { debut, fin, cout, taux, ...reste } = form
  const fait = await envoyer(async () => {
    const lue = await enregistrerSession(props.session?.id ?? null, {
      ...reste,
      date_debut: debut && localDate(debut),
      date_fin: fin && localDate(fin),
      cout: cout === null ? null : cout.toFixed(2),
      taux: form.devise === 'CDF' && taux !== null ? taux.toFixed(2) : null,
    })
    id = lue.id
  })
  if (!fait) return
  visible.value = false
  emit('fait', id)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="session ? 'Corriger la session' : 'Nouvelle session'"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '760px': '94vw' }"
    data-test="session-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="session-refus">
        {{ general }}
      </Message>
      <div class="paire">
        <div class="champ">
          <label for="session-formation">Formation</label>
          <Select
            v-model="form.formation"
            label-id="session-formation"
            aria-label="Formation"
            :options="choixFormations"
            option-label="intitule"
            option-value="id"
            filter
            placeholder="Choisir au catalogue"
            :invalid="Boolean(errors.formation)"
            data-test="session-formation"
            @update:model-value="choisirFormation"
          />
          <small v-for="m in errors.formation" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="session-organisme">Organisme</label>
          <Select
            v-model="form.organisme"
            label-id="session-organisme"
            aria-label="Organisme"
            :options="choixOrganismes"
            option-label="nom"
            option-value="id"
            filter
            placeholder="Choisir un organisme"
            :invalid="Boolean(errors.organisme)"
            data-test="session-organisme"
            @update:model-value="choisirOrganisme"
          />
          <small v-for="m in errors.organisme" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div v-for="champ in ['ville', 'pays'] as const" :key="champ" class="champ">
          <label :for="`session-${champ}`">{{ champ === 'ville' ? 'Ville' : 'Pays' }}</label>
          <InputText
            :id="`session-${champ}`"
            v-model="form[champ]"
            maxlength="80"
            autocomplete="off"
            :invalid="Boolean(errors[champ])"
          />
          <small v-for="m in errors[champ]" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <label class="case">
        <ToggleSwitch v-model="form.a_distance" data-test="session-distance" />
        À distance : les agents ne se déplacent pas
      </label>
      <div class="paire">
        <div class="champ">
          <label for="session-debut">Premier jour</label>
          <DatePicker
            v-model="form.debut"
            input-id="session-debut"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="Boolean(errors.date_debut)"
            data-test="session-debut"
          />
          <small v-for="m in errors.date_debut" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="session-fin">Dernier jour</label>
          <DatePicker
            v-model="form.fin"
            input-id="session-fin"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :min-date="form.debut ?? undefined"
            :invalid="Boolean(errors.date_fin)"
            data-test="session-fin"
          />
          <small v-for="m in errors.date_fin" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="session-heures">Durée, en heures</label>
          <InputNumber
            v-model="form.heures"
            input-id="session-heures"
            locale="fr-FR"
            :min="1"
            :max="5000"
            :invalid="Boolean(errors.heures)"
            data-test="session-heures"
          />
          <small v-for="m in errors.heures" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="session-places">Places (facultatif)</label>
          <InputNumber
            v-model="form.places"
            input-id="session-places"
            :min="1"
            :max="1000"
            :invalid="Boolean(errors.places)"
            data-test="session-places"
          />
          <small v-for="m in errors.places" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="session-cout">Coût total, voyage compris (facultatif)</label>
          <div class="montant">
            <InputNumber
              v-model="form.cout"
              input-id="session-cout"
              locale="fr-FR"
              :min="0"
              :max-fraction-digits="2"
              fluid
              :invalid="Boolean(errors.cout)"
              data-test="session-cout"
            />
            <Select
              v-model="form.devise"
              :options="['USD', 'CDF']"
              aria-label="Devise"
              data-test="session-devise"
            />
          </div>
          <small v-for="m in errors.cout" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div v-if="form.devise === 'CDF'" class="champ">
          <label for="session-taux">Taux du jour : 1 USD en CDF</label>
          <InputNumber
            v-model="form.taux"
            input-id="session-taux"
            locale="fr-FR"
            :min="0"
            :max-fraction-digits="2"
            :invalid="Boolean(errors.taux)"
            data-test="session-taux"
          />
          <small v-for="m in errors.taux" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="session-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.case {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
}

.montant {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--sy-space-2);
}
</style>
