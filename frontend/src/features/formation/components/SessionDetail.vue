<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  annulerSession,
  ETAT_SEVERITE,
  fetchSession,
  retirerInscription,
  validerInscriptions,
  type Participant,
  type SessionDetail,
} from '@/features/formation/api/sessions'
import { montant } from '@/features/paie/api/calcul'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import MotifDialog from '@/shared/forms/MotifDialog.vue'
import { formatDate } from '@/shared/utils/dates'

import CertificatDialog from './CertificatDialog.vue'
import InscrireDialog from './InscrireDialog.vue'
import IssueFormation from './IssueFormation.vue'
import ResultatsDialog from './ResultatsDialog.vue'
import SessionDialog from './SessionDialog.vue'

/** A session and its participants (training sessions D5 to D9). */
const props = defineProps<{ id: number }>()
defineEmits<{ retour: [] }>()
const auth = useAuthStore()
const toast = useToast()

const session = ref<SessionDetail | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
async function charger() {
  loading.value = true
  error.value = null
  try {
    session.value = await fetchSession(props.id)
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
onMounted(charger)

const vivante = computed(() => session.value !== null && session.value.etat !== 'annulee')
const peutCorriger = computed(() => vivante.value && auth.can('formation.change_session'))
const peutInscrire = computed(() => vivante.value && auth.can('formation.add_inscription'))
const infos = computed(() => {
  const s = session.value
  if (!s) return []
  const lues: [string, string][] = [
    ['Organisme', s.organisme_nom],
    ['Dates', `Du ${formatDate(s.date_debut)} au ${formatDate(s.date_fin)}`],
    ['Lieu', s.a_l_etranger ? `${s.lieu} (à l'étranger)` : s.lieu],
    ['Durée', `${s.heures} h`],
    ['Coût', s.cout === null ? 'Non renseigné' : `${montant(s.cout)} ${s.devise}`],
  ]
  if (s.taux && s.cout !== null) lues.push(['Taux', `1 USD = ${montant(s.taux)} CDF`])
  if (s.places) lues.push(['Places', `${s.inscrits} prises sur ${s.places}`])
  return lues
})

/** Those whose attendance and result can be entered (training results D1). */
const suivis = computed(() =>
  session.value?.etat === 'terminee'
    ? session.value.participants.filter((p) => p.statut === 'validee' && !p.retiree)
    : [],
)
const peutSaisir = computed(() => auth.can('formation.change_inscription'))
const saisie = ref(false)
const depot = ref(false)
function certifier(participant: Participant) {
  choisi.value = participant
  depot.value = true
}

const formulaire = ref(false)
const inscription = ref(false)
const annulation = ref(false)
const retrait = ref(false)
const choisi = ref<Participant | null>(null)
function retirer(participant: Participant) {
  choisi.value = participant
  retrait.value = true
}
function fait(summary: string) {
  toast.add({ severity: 'success', summary, life: 4000 })
  void charger()
}

const envoi = ref(false)
async function valider() {
  envoi.value = true
  try {
    session.value = await validerInscriptions(props.id)
    toast.add({ severity: 'success', summary: 'Inscriptions validées.', life: 4000 })
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 8000 })
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <Button
    label="Toutes les sessions"
    icon="pi pi-arrow-left"
    severity="secondary"
    text
    data-test="session-retour"
    @click="$emit('retour')"
  />
  <Message v-if="error" severity="error" :closable="false" data-test="session-erreur">
    La session n'a pas pu être chargée : {{ error }}
  </Message>
  <template v-if="session">
    <header class="entete">
      <h3>{{ session.formation_intitule }}</h3>
      <Tag :value="session.etat_libelle" :severity="ETAT_SEVERITE[session.etat]" />
      <span class="gestes">
        <Button
          v-if="peutCorriger"
          label="Corriger"
          icon="pi pi-pencil"
          size="small"
          severity="secondary"
          outlined
          data-test="session-corriger"
          @click="formulaire = true"
        />
        <Button
          v-if="peutCorriger && !session.participants.some((p) => p.presence)"
          label="Annuler la session"
          size="small"
          severity="danger"
          text
          data-test="session-annuler"
          @click="annulation = true"
        />
      </span>
    </header>
    <Message
      v-if="session.etat === 'annulee'"
      severity="warn"
      :closable="false"
      data-test="session-annulee"
    >
      Cette session n'a pas eu lieu : « {{ session.motif_annulation }} »
    </Message>
    <dl class="infos">
      <div v-for="[libelle, valeur] in infos" :key="libelle">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd>{{ valeur }}</dd>
      </div>
    </dl>

    <div class="entete">
      <h4>Participants</h4>
      <span class="gestes">
        <Button
          v-if="session.a_valider && vivante"
          :label="`Valider les inscriptions (${session.a_valider})`"
          icon="pi pi-check"
          size="small"
          :loading="envoi"
          data-test="session-valider"
          @click="valider"
        />
        <Button
          v-if="peutSaisir && suivis.length"
          :label="session.a_saisir ? 'Saisir les résultats' : 'Corriger les résultats'"
          icon="pi pi-list-check"
          size="small"
          :severity="session.a_saisir ? undefined : 'secondary'"
          data-test="session-resultats"
          @click="saisie = true"
        />
        <Button
          v-if="peutInscrire"
          label="Inscrire des agents"
          icon="pi pi-user-plus"
          size="small"
          :severity="session.a_valider || suivis.length ? 'secondary' : undefined"
          data-test="session-inscrire"
          @click="inscription = true"
        />
      </span>
    </div>
    <DataTable
      :value="session.participants"
      :loading="loading"
      data-key="id"
      size="small"
      class="liste"
      data-test="participants"
    >
      <template #empty>
        <p class="sy-muted vide">Aucun agent inscrit.</p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent } }">{{
            data.agent_nom
          }}</RouterLink>
          <span class="bloc sy-muted sy-num">{{ data.matricule }}</span>
        </template>
      </Column>
      <Column header="Service">
        <template #body="{ data }">{{ data.unite ?? '—' }}</template>
      </Column>
      <Column header="Inscription">
        <template #body="{ data }">
          <Tag
            :value="data.retiree ? 'Retirée' : data.statut_libelle"
            :severity="data.retiree ? 'secondary' : statutOperationSeverity(data.statut)"
            data-test="participant-statut"
          />
          <span v-if="data.motif_retrait || data.rejet" class="bloc motif">
            « {{ data.motif_retrait || data.rejet }} »
          </span>
        </template>
      </Column>
      <Column v-if="suivis.length" header="Résultat">
        <template #body="{ data }">
          <IssueFormation :issue="data" :agent="data.agent" />
        </template>
      </Column>
      <Column v-if="peutCorriger">
        <template #header><span class="sr">Actions</span></template>
        <template #body="{ data }">
          <Button
            v-if="peutSaisir && data.presence && data.presence !== 'absent'"
            label="Certificat"
            size="small"
            severity="secondary"
            text
            :aria-label="`Certificat de ${data.agent_nom}`"
            data-test="participant-certificat"
            @click="certifier(data)"
          />
          <Button
            v-if="data.statut === 'validee' && !data.retiree && !data.presence"
            label="Retirer"
            size="small"
            severity="secondary"
            text
            :aria-label="`Retirer ${data.agent_nom}`"
            data-test="participant-retirer"
            @click="retirer(data)"
          />
        </template>
      </Column>
    </DataTable>

    <SessionDialog
      v-model:visible="formulaire"
      :session="session"
      @fait="fait('Session corrigée.')"
    />
    <InscrireDialog
      v-model:visible="inscription"
      :session="id"
      @fait="(n) => fait(n > 1 ? `${n} agents inscrits.` : 'Agent inscrit.')"
    />
    <ResultatsDialog
      v-model:visible="saisie"
      :session="id"
      :heures="session.heures"
      :participants="suivis"
      @fait="fait('Résultats enregistrés.')"
    />
    <CertificatDialog
      v-model:visible="depot"
      :participant="choisi"
      :session="session"
      @fait="fait('Certificat enregistré.')"
    />
    <MotifDialog
      v-model:visible="annulation"
      titre="Annuler la session"
      action="Annuler la session"
      :faire="(motif) => annulerSession(id, motif)"
      @fait="fait('Session annulée.')"
    >
      La session reste dans la liste, marquée annulée. Elle ne changera plus.
    </MotifDialog>
    <MotifDialog
      v-model:visible="retrait"
      titre="Retirer un participant"
      action="Retirer"
      :faire="(motif) => retirerInscription(choisi!.id, motif)"
      @fait="fait('Participant retiré.')"
    >
      {{ choisi?.agent_nom }} ne suivra pas cette session. Sa place se libère.
    </MotifDialog>
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
  margin: var(--sy-space-4) 0 var(--sy-space-3);
}

h3,
h4 {
  margin: 0;
}

.gestes {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin-left: auto;
}

.infos {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
  gap: var(--sy-space-3);
  margin: 0;
}

.infos dt {
  font-size: 0.85rem;
}

.infos dd {
  margin: 0;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.motif {
  min-width: 12rem;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
