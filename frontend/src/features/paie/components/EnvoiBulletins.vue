<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  envoyerBulletins,
  fetchEnvois,
  type Envois,
  type EnvoisPossibles,
  type IssueEnvoi,
} from '@/features/paie/api/envois'
import { messagesErreur } from '@/features/validations/components/statuts'
import { nomMois } from '@/shared/utils/dates'

/**
 * The payslips of a closed month by email (payslips by email D6, D11, D13, D15): what each agent's
 * became, the sending of what is left. The addresses are never shown (principle 9).
 */
const props = defineProps<{ periode: number; mois: string }>()

const auth = useAuthStore()
const envois = ref<Envois | null>(null)
const error = ref<string | null>(null)
const dialogue = ref(false)
const refus = ref<string | null>(null)
const envoi = ref(false)
const detail = ref(false)
const filtre = ref<IssueEnvoi | 'a_envoyer' | 'tous'>('tous')
const recherche = ref('')
let minuteur: ReturnType<typeof setTimeout> | null = null

const SEVERITES: Record<IssueEnvoi | 'a_envoyer', string> = {
  envoye: 'success',
  sans_adresse: 'warn',
  decede: 'secondary',
  echec: 'danger',
  a_envoyer: 'info',
}
const LIBELLES: Record<IssueEnvoi | 'a_envoyer', string> = {
  envoye: 'Envoyés',
  echec: 'Échecs',
  sans_adresse: 'Sans adresse',
  decede: 'Décédés',
  a_envoyer: 'À envoyer',
}

const possibles = computed<EnvoisPossibles | null>(() =>
  envois.value?.envoyable ? envois.value : null,
)
const totaux = computed(() => {
  const p = possibles.value
  if (!p) return []
  return (Object.keys(LIBELLES) as (keyof typeof LIBELLES)[])
    .filter((cle) => p.totaux[cle] > 0)
    .map((cle) => ({ cle, libelle: LIBELLES[cle], nombre: p.totaux[cle] }))
})
const restant = computed(() => (possibles.value ? possibles.value.previsions.partiront : 0))
const peutEnvoyer = computed(
  () =>
    auth.can('paie.envoyer_bulletins') &&
    possibles.value !== null &&
    !possibles.value.en_cours &&
    restant.value > 0,
)
const libelleBouton = computed(() =>
  possibles.value?.lot ? 'Renvoyer ce qui reste' : 'Envoyer les bulletins par courriel',
)
const lignes = computed(() => {
  const p = possibles.value
  if (!p) return []
  const texte = recherche.value.trim().toLowerCase()
  return p.agents.filter(
    (l) =>
      (filtre.value === 'tous' || (l.issue ?? 'a_envoyer') === filtre.value) &&
      (!texte || `${l.nom} ${l.matricule} ${l.unite}`.toLowerCase().includes(texte)),
  )
})
const dernier = computed(() => {
  const lot = possibles.value?.lot
  if (!lot) return ''
  const par = lot.lance_par ? `, par ${lot.lance_par}` : ''
  return `Dernier envoi le ${quand(lot.fin ?? lot.lance_le)}${par}.`
})
const filtres = computed(() => [
  { valeur: 'tous', libelle: 'Toutes les issues' },
  ...totaux.value.map((t) => ({ valeur: t.cle, libelle: t.libelle })),
])

function arreter() {
  if (minuteur) clearTimeout(minuteur)
  minuteur = null
}

async function charger() {
  arreter()
  try {
    envois.value = await fetchEnvois(props.periode)
    error.value = null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  // The worker sends: the report follows it until it is done.
  if (possibles.value?.en_cours) minuteur = setTimeout(charger, 3000)
}

watch(
  () => props.periode,
  () => {
    envois.value = null
    detail.value = false
    filtre.value = 'tous'
    recherche.value = ''
    charger()
  },
  { immediate: true },
)
onBeforeUnmount(arreter)

function demander() {
  refus.value = null
  dialogue.value = true
}

async function confirmer() {
  if (envoi.value) return
  envoi.value = true
  refus.value = null
  try {
    envois.value = await envoyerBulletins(props.periode)
    dialogue.value = false
    await charger()
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    envoi.value = false
  }
}

function quand(iso: string | null): string {
  return iso
    ? new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
    : '—'
}
</script>

<template>
  <div class="envois" data-test="envois">
    <div class="entete">
      <h4>Bulletins par courriel</h4>
      <Button
        v-if="peutEnvoyer"
        :label="libelleBouton"
        icon="pi pi-envelope"
        size="small"
        data-test="envois-envoyer"
        @click="demander"
      />
    </div>

    <p v-if="error" class="erreur" data-test="envois-erreur">{{ error }}</p>
    <p v-else-if="envois && !envois.envoyable" class="sy-muted" data-test="envois-blocage">
      {{ envois.blocage }}
    </p>
    <template v-else-if="possibles">
      <p v-if="possibles.en_cours" class="sy-muted" data-test="envois-en-cours">
        <i class="pi pi-spin pi-spinner" aria-hidden="true" />
        Envoi en cours, lancé par {{ possibles.lot?.lance_par ?? '—' }} le
        {{ quand(possibles.lot?.lance_le ?? null) }}. La page suit l’envoi.
      </p>
      <p v-else-if="possibles.lot" class="sy-muted" data-test="envois-dernier">
        {{ dernier }}
        <span v-if="possibles.lot.erreur" class="erreur">{{ possibles.lot.erreur }}</span>
      </p>
      <p v-else class="sy-muted" data-test="envois-jamais">
        Les bulletins de {{ nomMois(mois) }} n’ont pas encore été envoyés. Chaque agent reçoit le
        sien à l’adresse de ses coordonnées, en PDF.
      </p>

      <div class="totaux" data-test="envois-totaux">
        <Tag
          v-for="t in totaux"
          :key="t.cle"
          :severity="SEVERITES[t.cle]"
          :value="`${t.libelle} : ${t.nombre}`"
          :data-test="`envois-total-${t.cle}`"
        />
        <Button
          :label="detail ? 'Masquer les agents' : 'Voir les agents'"
          :icon="detail ? 'pi pi-angle-up' : 'pi pi-angle-down'"
          text
          size="small"
          data-test="envois-detail"
          @click="detail = !detail"
        />
      </div>

      <template v-if="detail">
        <div class="filtres">
          <InputText
            v-model="recherche"
            placeholder="Chercher un agent"
            aria-label="Chercher un agent"
            data-test="envois-recherche"
          />
          <Select
            v-model="filtre"
            :options="filtres"
            option-label="libelle"
            option-value="valeur"
            aria-label="Issue"
            data-test="envois-filtre"
          />
        </div>
        <DataTable
          :value="lignes"
          data-key="bulletin"
          size="small"
          paginator
          :rows="20"
          :always-show-paginator="false"
          data-test="envois-agents"
        >
          <template #empty>Aucun agent.</template>
          <Column header="Agent">
            <template #body="{ data }">
              <div>{{ data.nom }}</div>
              <small class="sy-muted">{{ data.matricule }} · {{ data.unite }}</small>
            </template>
          </Column>
          <Column header="Issue">
            <template #body="{ data }">
              <Tag
                :value="data.issue_libelle"
                :severity="SEVERITES[(data.issue ?? 'a_envoyer') as IssueEnvoi | 'a_envoyer']"
                data-test="envois-issue"
              />
              <div class="sy-num sy-muted le-etroit">{{ quand(data.le) }}</div>
              <div v-if="data.erreur" class="erreur detail-erreur" data-test="envois-raison">
                {{ data.erreur }}
              </div>
            </template>
          </Column>
          <Column header="Le" header-class="col-le" body-class="col-le">
            <template #body="{ data }">
              <span class="sy-num">{{ quand(data.le) }}</span>
            </template>
          </Column>
        </DataTable>
      </template>
    </template>
  </div>

  <Dialog
    v-model:visible="dialogue"
    modal
    header="Envoyer les bulletins par courriel"
    :draggable="false"
    :style="{ width: '30rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="envois-dialog"
  >
    <form class="form" novalidate @submit.prevent="confirmer">
      <Message v-if="refus" severity="error" :closable="false" data-test="envois-refus">
        {{ refus }}
      </Message>
      <template v-if="possibles">
        <p>
          Envoyer par courriel les bulletins de <strong>{{ nomMois(mois) }}</strong> :
          <strong data-test="envois-partiront">{{ possibles.previsions.partiront }}</strong>
          {{ possibles.previsions.partiront > 1 ? 'agents les recevront' : 'agent le recevra' }},
          chacun à l’adresse de ses coordonnées.
        </p>
        <p
          v-if="possibles.previsions.sans_adresse"
          class="sy-muted"
          data-test="envois-sans-adresse"
        >
          {{ possibles.previsions.sans_adresse }}
          {{ possibles.previsions.sans_adresse > 1 ? 'agents n’ont' : 'agent n’a' }} pas d’adresse :
          l’Administration du personnel peut la saisir, puis vous renverrez.
        </p>
        <p v-if="possibles.previsions.decedes" class="sy-muted" data-test="envois-decedes">
          Le bulletin d’un agent décédé ne part pas : il accompagne son décompte final.
        </p>
        <p class="sy-muted">
          Le service d’envoi s’en charge : vous pouvez quitter la page. Un bulletin déjà envoyé ne
          repart jamais.
        </p>
      </template>
      <div class="boutons">
        <Button type="button" label="Annuler" severity="secondary" text @click="dialogue = false" />
        <Button
          type="submit"
          label="Envoyer"
          icon="pi pi-send"
          :loading="envoi"
          data-test="envois-confirmer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.envois {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-4);
  padding-top: var(--sy-space-4);
  border-top: 1px solid var(--sy-border);
}

.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-2);
}

h4,
p {
  margin: 0;
}

.totaux,
.filtres {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.erreur {
  color: var(--sy-danger);
}

.detail-erreur {
  margin-top: var(--sy-space-1);
  font-size: 0.8rem;
}

.le-etroit {
  display: none;
  font-size: 0.8rem;
}

@media (max-width: 640px) {
  .le-etroit {
    display: block;
  }

  :deep(.col-le) {
    display: none;
  }
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.boutons {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}
</style>
