<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'

import { searchAgents, type AgentResume } from '@/features/agents/api/agents'
import {
  corrigerHeures,
  fetchApercuHeures,
  formatMinutes,
  repartition,
  saisirHeures,
  type ApercuHeures,
  type HeuresSaisie,
  type HeuresSup,
  type RefusSaisie,
} from '@/features/agents/api/heuresSup'
import { ACCEPT, agentLibelle, checkFile } from '@/features/agents/components/documents'
import { messagesErreur } from '@/features/validations/components/statuts'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * « Ajouter des heures » (overtime D13): one authorisation, one date and time, several agents,
 * saved and submitted together or not at all; the split by band and the agents who pass the
 * monthly ceiling show before saving. It also corrects a draft or rejected entry (D10), which
 * keeps its document unless another is chosen. The server checks every rule.
 */
const props = defineProps<{
  /** Agents chosen at the start: the fiche's. */
  agents?: AgentResume[]
  /** The entry being corrected, or null. */
  heures?: HeuresSup | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [nombre: number] }>()

/** Every quarter of an hour (D7). */
const HEURES = Array.from(
  { length: 96 },
  (_, i) =>
    `${String(Math.floor(i / 4)).padStart(2, '0')}:${String((i % 4) * 15).padStart(2, '0')}`,
)

const form = reactive({
  agents: [] as AgentResume[],
  date: null as Date | null,
  heure_debut: null as string | null,
  heure_fin: null as string | null,
  travail: '',
  date_autorisation: null as Date | null,
  autorise_par: '',
  fichier: null as File | null,
})
const suggestions = ref<AgentResume[]>([])
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const refus = ref<RefusSaisie[]>([])
const sending = ref(false)
const formulaire = ref<HTMLFormElement | null>(null)
const fichierInput = ref<HTMLInputElement | null>(null)

const titre = computed(() => (props.heures ? 'Corriger les heures' : 'Ajouter des heures'))
const aujourdhui = new Date()

watch(
  visible,
  (open) => {
    if (!open) return
    const h = props.heures
    form.agents = [...(props.agents ?? [])]
    form.date = parseDate(h?.date)
    form.heure_debut = h?.heure_debut ?? null
    form.heure_fin = h?.heure_fin ?? null
    form.travail = h?.travail ?? ''
    form.date_autorisation = parseDate(h?.date_autorisation)
    form.autorise_par = h?.autorise_par ?? ''
    form.fichier = null
    if (fichierInput.value) fichierInput.value.value = ''
    errors.value = {}
    general.value = null
    refus.value = []
  },
  { immediate: true },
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

// The split and the ceiling (D13).
const apercu = ref<ApercuHeures | null>(null)
const apercuErreurs = ref<string[]>([])
let demande = 0
watch(
  () => [visible.value, form.date, form.heure_debut, form.heure_fin, form.agents] as const,
  async ([open, jour, debut, fin, agents]) => {
    const n = ++demande
    if (!open || !jour || !debut || !fin) {
      apercu.value = null
      apercuErreurs.value = []
      return
    }
    try {
      const data = await fetchApercuHeures({
        date: localDate(jour),
        heure_debut: debut,
        heure_fin: fin,
        agents: agents.map((a) => a.id),
        heures: props.heures?.id ?? null,
      })
      if (n !== demande) return
      apercu.value = data
      apercuErreurs.value = []
    } catch (e) {
      if (n !== demande) return
      apercu.value = null
      apercuErreurs.value = messagesErreur(e)
    }
  },
  { immediate: true },
)

function choisirFichier(event: Event) {
  form.fichier = (event.target as HTMLInputElement).files?.[0] ?? null
  const message = form.fichier ? checkFile(form.fichier, null) : null
  errors.value = { ...errors.value, fichier: message ? [message] : [] }
}

function saisie(): HeuresSaisie {
  return {
    date: form.date ? localDate(form.date) : null,
    heure_debut: form.heure_debut,
    heure_fin: form.heure_fin,
    travail: form.travail.trim(),
    date_autorisation: form.date_autorisation ? localDate(form.date_autorisation) : null,
    autorise_par: form.autorise_par.trim(),
    fichier: form.fichier,
  }
}

/** The form scrolls inside the dialog: bring the refusal, at its top, into sight. */
async function montrerErreur() {
  await nextTick()
  formulaire.value?.querySelector('.error, .refus')?.scrollIntoView?.({ block: 'nearest' })
}

async function enregistrer() {
  if (!props.heures && !form.agents.length) {
    errors.value = { agents: ['Choisissez au moins un agent.'] }
    void montrerErreur()
    return
  }
  sending.value = true
  errors.value = {}
  general.value = null
  refus.value = []
  try {
    let nombre = 1
    if (props.heures) {
      await corrigerHeures(props.heures.agent, props.heures.id, saisie())
    } else {
      nombre = (
        await saisirHeures(
          form.agents.map((a) => a.id),
          saisie(),
        )
      ).heures
    }
    visible.value = false
    emit('enregistre', nombre)
  } catch (e) {
    const agents = e instanceof ApiError && (e.body as { agents?: unknown } | undefined)?.agents
    if (Array.isArray(agents) && typeof agents[0] === 'object') {
      refus.value = agents as RefusSaisie[]
    } else if (e instanceof ApiError) {
      const { __all__: tous, ...champs } = e.fieldErrors
      errors.value = champs
      const message = [...(tous ?? []), ...messagesHorsChamps(e)].join(' ')
      general.value = message || (Object.keys(champs).length ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
    void montrerErreur()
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
    :header="titre"
    :style="{ width: '40rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="heures-dialog"
  >
    <form ref="formulaire" class="form" @submit.prevent="enregistrer">
      <Message
        v-if="refus.length"
        severity="error"
        :closable="false"
        class="refus"
        data-test="heures-refus"
      >
        Rien n'a été enregistré.
        <span v-for="r in refus" :key="r.agent" class="bloc">
          <strong>{{ r.nom }}</strong> : {{ r.erreurs.join(' ') }}
        </span>
      </Message>
      <Message
        v-if="general"
        severity="error"
        :closable="false"
        class="refus"
        data-test="heures-erreur"
      >
        {{ general }}
      </Message>
      <div class="grille">
        <div v-if="!heures" class="field large">
          <label for="heures-agents">Agents</label>
          <AutoComplete
            v-model="form.agents"
            input-id="heures-agents"
            multiple
            fluid
            :suggestions="suggestions"
            :option-label="agentLibelle"
            :placeholder="form.agents.length ? undefined : 'Matricule ou nom'"
            :invalid="!!erreur('agents').length"
            data-test="heures-agents"
            @complete="complete"
          />
          <small v-for="m in erreur('agents')" :key="m" class="error">{{ m }}</small>
        </div>
        <label class="field">
          <span>Date</span>
          <DatePicker
            v-model="form.date"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :max-date="aujourdhui"
            :invalid="!!erreur('date').length"
            data-test="heures-date"
          />
          <small v-for="m in erreur('date')" :key="m" class="error">{{ m }}</small>
        </label>
        <div class="horaire">
          <label class="field">
            <span>De</span>
            <Select
              v-model="form.heure_debut"
              :options="HEURES"
              filter
              aria-label="Heure de début"
              :invalid="!!erreur('heure_debut').length"
              data-test="heures-debut"
            />
          </label>
          <label class="field">
            <span>À</span>
            <Select
              v-model="form.heure_fin"
              :options="HEURES"
              filter
              aria-label="Heure de fin"
              :invalid="!!erreur('heure_fin').length"
              data-test="heures-fin"
            />
          </label>
          <small
            v-for="m in [...erreur('heure_debut'), ...erreur('heure_fin')]"
            :key="m"
            class="error entier"
          >
            {{ m }}
          </small>
        </div>
        <div v-if="apercu" class="field large" data-test="heures-apercu">
          <span class="sy-num">
            <strong>{{ formatMinutes(apercu.minutes) }}</strong
            ><template v-if="apercu.lendemain">, fin le lendemain</template> :
            {{ repartition(apercu.tranches) }}
          </span>
          <Message
            v-if="apercu.au_dela.length"
            severity="warn"
            :closable="false"
            data-test="heures-au-dela"
          >
            Approbation de la Direction RH requise.
            <span v-for="a in apercu.au_dela" :key="a.agent" class="bloc">
              {{ a.nom }} : {{ a.motif }}
            </span>
          </Message>
        </div>
        <Message
          v-else-if="apercuErreurs.length"
          severity="warn"
          :closable="false"
          class="large"
          data-test="heures-apercu-erreur"
        >
          {{ apercuErreurs.join(' ') }}
        </Message>
        <label class="field large">
          <span>Travail effectué</span>
          <Textarea
            v-model="form.travail"
            rows="2"
            auto-resize
            :invalid="!!erreur('travail').length"
            data-test="heures-travail"
          />
          <small v-for="m in erreur('travail')" :key="m" class="error">{{ m }}</small>
        </label>
        <fieldset class="large autorisation">
          <legend>Autorisation préalable</legend>
          <div class="grille">
            <label class="field">
              <span>Date de l'autorisation</span>
              <DatePicker
                v-model="form.date_autorisation"
                date-format="dd/mm/yy"
                show-icon
                icon-display="input"
                :max-date="form.date ?? aujourdhui"
                :invalid="!!erreur('date_autorisation').length"
                data-test="heures-date-autorisation"
              />
              <small v-for="m in erreur('date_autorisation')" :key="m" class="error">{{ m }}</small>
            </label>
            <label class="field">
              <span>Autorisé par</span>
              <InputText
                v-model="form.autorise_par"
                maxlength="150"
                :invalid="!!erreur('autorise_par').length"
                data-test="heures-autorise-par"
              />
              <small v-for="m in erreur('autorise_par')" :key="m" class="error">{{ m }}</small>
            </label>
            <div class="field large">
              <span id="heures-fichier-label">Document signé</span>
              <!-- The native button speaks the browser's language: a French one opens it. -->
              <input
                ref="fichierInput"
                type="file"
                :accept="ACCEPT"
                aria-labelledby="heures-fichier-label"
                class="file"
                tabindex="-1"
                data-test="heures-fichier"
                @change="choisirFichier"
              />
              <div class="fichier">
                <Button
                  :label="
                    form.fichier || heures?.document ? 'Changer de fichier' : 'Choisir un fichier'
                  "
                  icon="pi pi-paperclip"
                  severity="secondary"
                  outlined
                  size="small"
                  @click="fichierInput?.click()"
                />
                <span class="sy-muted nom">
                  {{ form.fichier?.name ?? heures?.document?.nom ?? 'PDF, JPEG ou PNG' }}
                </span>
              </div>
              <small v-if="!heures && form.agents.length > 1" class="sy-muted">
                Une copie est versée au dossier de chaque agent.
              </small>
              <small v-for="m in erreur('fichier')" :key="m" class="error">{{ m }}</small>
            </div>
          </div>
        </fieldset>
      </div>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        :label="heures ? 'Enregistrer' : 'Enregistrer et soumettre'"
        icon="pi pi-check"
        :loading="sending"
        data-test="heures-enregistrer"
        @click="enregistrer"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr));
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  min-width: 0;
}

.horaire {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--sy-space-2);
  align-content: start;
}

.entier,
.large {
  grid-column: 1 / -1;
}

.autorisation {
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-md);
  padding: var(--sy-space-2) var(--sy-space-3) var(--sy-space-3);
  margin: 0;
  min-width: 0;
}

.autorisation legend {
  padding: 0 var(--sy-space-1);
}

.file {
  display: none;
}

.fichier {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.nom {
  overflow-wrap: anywhere;
}

.bloc {
  display: block;
}

.error {
  color: var(--sy-danger);
}
</style>
