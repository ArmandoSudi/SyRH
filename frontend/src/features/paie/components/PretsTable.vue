<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import {
  fetchPrets,
  type ChangementPret,
  type EtatPret,
  type Pret,
  type Prets,
} from '@/features/paie/api/prets'
import ChangementPretDialog from '@/features/paie/components/ChangementPretDialog.vue'
import PretDetailDialog from '@/features/paie/components/PretDetailDialog.vue'
import PretDialog from '@/features/paie/components/PretDialog.vue'
import { messagesErreur } from '@/features/validations/components/statuts'
import { deMois, nomMois } from '@/shared/utils/dates'

// « Prêts et avances »: what the ARPTC lent and what is left to withhold (advances and loans D15).
const auth = useAuthStore()
const toast = useToast()

const donnees = ref<Prets | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const recherche = ref('')
const filtre = ref<EtatPret | null>(null)

const saisie = ref(false)
const corrige = ref<Pret | null>(null)
const vu = ref<Pret | null>(null)
const change = ref<Pret | null>(null)
const changement = ref<ChangementPret | null>(null)

const peutSaisir = computed(() => auth.can('paie.saisir_prets'))

async function load() {
  loading.value = true
  error.value = null
  try {
    donnees.value = await fetchPrets()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
onMounted(load)

const prets = computed(() => donnees.value?.prets ?? [])
const options = computed(() =>
  (donnees.value?.etats ?? [])
    .map((e) => ({ ...e, nombre: prets.value.filter((p) => p.etat === e.code).length }))
    .filter((e) => e.nombre)
    .map((e) => ({ value: e.code, label: `${e.libelle} (${e.nombre})` })),
)
const reste = computed(() =>
  prets.value
    .filter((p) => p.statut === 'validee')
    .reduce((somme, p) => somme + Number(p.reste), 0),
)
/** They still owe, and no pay withholds anything from them (D11, D15). */
const horsService = computed(() =>
  prets.value.filter((p) => p.hors_service && p.statut === 'validee' && Number(p.reste)),
)

const plat = (texte: string) =>
  texte
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
const visibles = computed(() => {
  const mots = plat(recherche.value).split(/\s+/).filter(Boolean)
  return prets.value.filter((p) => {
    if (filtre.value && p.etat !== filtre.value) return false
    const texte = plat(
      `${p.matricule} ${p.agent_nom} ${p.nature_libelle} ${p.banque_libelle ?? ''} ${p.motif}`,
    )
    return mots.every((mot) => texte.includes(mot))
  })
})

const SEVERITES: Record<EtatPret, string> = {
  attente: 'info',
  rejete: 'danger',
  a_venir: 'secondary',
  en_cours: 'success',
  suspendu: 'warn',
  solde: 'secondary',
  arrete: 'secondary',
}
const ouvert = (p: Pret) => p.changements.find((c) => c.statut !== 'validee')

function saisir(pret: Pret | null) {
  corrige.value = pret
  saisie.value = true
}

function changer(c: ChangementPret | null) {
  changement.value = c
  change.value = vu.value
  vu.value = null
}

function fait(texte: string) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  change.value = null
  void load()
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="prets-error">
    Les prêts et avances n'ont pas pu être chargés : {{ error }}
  </Message>

  <template v-if="donnees">
    <div class="toolbar" role="search" aria-label="Filtrer les prêts et avances">
      <label class="field">
        <span class="sy-muted">Agent ou motif</span>
        <InputText
          v-model="recherche"
          aria-label="Agent ou motif"
          class="recherche"
          data-test="prets-recherche"
        />
      </label>
      <label class="field">
        <span class="sy-muted">État</span>
        <Select
          v-model="filtre"
          :options="options"
          option-label="label"
          option-value="value"
          placeholder="Tous"
          aria-label="État"
          show-clear
          class="filtre"
          data-test="prets-filtre"
        />
      </label>
      <Button
        v-if="peutSaisir"
        label="Nouveau prêt ou avance"
        icon="pi pi-plus"
        class="ajouter"
        data-test="prets-ajouter"
        @click="saisir(null)"
      />
    </div>
    <p v-if="reste" class="resume" data-test="prets-reste">
      <span class="sy-muted">Reste à retenir, tous les prêts et avances :</span>
      <strong class="sy-num">{{ montant(reste) }} USD</strong>
    </p>
    <Message
      v-if="horsService.length"
      severity="warn"
      :closable="false"
      class="message"
      data-test="prets-hors-service"
    >
      Aucune paie ne retient plus rien à ces agents, qui ne sont pas en service :
      <template v-for="(p, n) in horsService" :key="p.id"
        ><template v-if="n"> ; </template>{{ p.agent_nom }} ({{ p.agent_statut.toLowerCase() }}),
        <span class="sy-num">{{ montant(p.reste) }} USD</span></template
      >.
    </Message>

    <DataTable
      :value="visibles"
      :loading="loading"
      data-key="id"
      paginator
      :rows="25"
      :always-show-paginator="false"
      class="table"
      data-test="prets"
    >
      <template #empty>
        <p class="sy-muted empty">
          {{
            prets.length
              ? 'Aucun prêt ne correspond à ces filtres.'
              : "Aucun prêt ni avance n'est enregistré."
          }}
        </p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent } }">
            {{ data.agent_nom }}
          </RouterLink>
          <div class="sy-muted petit sy-num">{{ data.matricule }}</div>
        </template>
      </Column>
      <Column header="Prêt ou avance">
        <template #body="{ data }">
          {{ data.nature_libelle }} de
          <span class="sy-num">{{ montant(data.montant) }} USD</span>
          <div v-if="data.banque_libelle" class="sy-muted petit" data-test="pret-banque-ligne">
            {{ data.banque_libelle }}, {{ data.cause_libelle?.toLowerCase() }}
          </div>
          <div class="sy-muted petit">
            <template v-if="data.cause === 'deces'">Avec le décompte final</template>
            <template v-else>
              {{ data.nombre_mois }} mois à partir {{ deMois(data.premier_mois) }}
            </template>
          </div>
          <div class="sy-muted petit motif">« {{ data.motif }} »</div>
        </template>
      </Column>
      <Column header="Mensualité" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.mensualite) }}</span>
        </template>
      </Column>
      <Column header="Reste (USD)" class="droite">
        <template #body="{ data }">
          <strong class="sy-num">{{ montant(data.reste) }}</strong>
          <div v-if="data.fin_prevue && data.statut === 'validee'" class="sy-muted petit">
            fin prévue : {{ nomMois(data.fin_prevue) }}
          </div>
        </template>
      </Column>
      <Column header="État">
        <template #body="{ data }">
          <Tag :value="data.etat_libelle" :severity="SEVERITES[data.etat as EtatPret]" />
          <div v-if="data.motif_rejet" class="petit motif">« {{ data.motif_rejet }} »</div>
          <div v-if="ouvert(data)" class="sy-muted petit" data-test="pret-changement-ouvert">
            {{ ouvert(data)!.genre_libelle }} :
            {{ ouvert(data)!.statut === 'rejetee' ? 'à corriger' : 'attend sa validation' }}
          </div>
        </template>
      </Column>
      <Column class="actions-col">
        <template #body="{ data }">
          <Button
            v-if="data.etat === 'rejete' && peutSaisir"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            severity="secondary"
            outlined
            :aria-label="`Corriger la saisie de ${data.agent_nom}`"
            data-test="pret-corriger"
            @click="saisir(data)"
          />
          <Button
            v-else
            label="Voir"
            icon="pi pi-angle-right"
            icon-pos="right"
            text
            size="small"
            :aria-label="`Voir le prêt de ${data.agent_nom}`"
            data-test="pret-voir"
            @click="vu = data"
          />
        </template>
      </Column>
    </DataTable>

    <PretDialog v-model:visible="saisie" :donnees="donnees" :pret="corrige" @fait="fait" />
    <PretDetailDialog
      :pret="vu"
      :peut-saisir="peutSaisir"
      @close="vu = null"
      @changer="changer(null)"
      @corriger="changer"
    />
    <ChangementPretDialog
      :pret="change"
      :changement="changement"
      :prochain-mois="donnees.prochain_mois"
      @close="change = null"
      @fait="fait"
    />
  </template>
  <p v-else-if="loading" class="sy-muted empty">Chargement des prêts et avances…</p>
</template>

<style scoped>
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.field > span:first-child {
  font-size: 0.85rem;
}

.recherche,
.filtre {
  width: 16rem;
  max-width: 100%;
}

.ajouter {
  margin-left: auto;
}

.resume {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin: var(--sy-space-3) 0 0;
}

.message {
  margin-top: var(--sy-space-3);
}

.table {
  margin-top: var(--sy-space-4);
}

.table :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.table :deep(.p-datatable-tbody > tr > td) {
  vertical-align: top;
}

.table :deep(.droite) {
  text-align: right;
}

.table :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.table :deep(.actions-col) {
  width: 1%;
  white-space: nowrap;
  text-align: right;
}

.petit {
  font-size: 0.8rem;
}

.motif {
  max-width: 22rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
