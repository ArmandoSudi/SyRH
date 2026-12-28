<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Tag from 'primevue/tag'

import { montant } from '@/features/paie/api/calcul'
import {
  courrierUrl,
  fetchRetenues,
  type ChangementPret,
  type Pret,
  type RetenuePret,
} from '@/features/paie/api/prets'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { deMois, decalerMois, formatDate, nomMois } from '@/shared/utils/dates'

// A loan's instalments, month by month, and its changes (advances and loans D15).
const props = defineProps<{ pret: Pret | null; peutSaisir: boolean }>()
const emit = defineEmits<{ close: []; changer: []; corriger: [changement: ChangementPret] }>()

const retenues = ref<RetenuePret[] | null>(null)
const error = ref<string | null>(null)

watch(
  () => props.pret?.id,
  async (id) => {
    retenues.value = null
    error.value = null
    if (id === undefined) return
    try {
      const lues = (await fetchRetenues(id)).retenues
      if (props.pret?.id === id) retenues.value = lues
    } catch (e) {
      if (props.pret?.id === id) error.value = messagesErreur(e).join(' ')
    }
  },
  { immediate: true },
)

function texte(c: ChangementPret): string {
  if (c.genre === 'suspension') {
    const fin = decalerMois(c.premier_mois!, c.nombre_mois! - 1)
    return c.nombre_mois === 1
      ? nomMois(c.premier_mois!)
      : `${deMois(c.premier_mois!)} à ${nomMois(fin)}`
  }
  if (c.genre === 'remboursement')
    return `${montant(c.montant)} USD, reçus le ${formatDate(c.recu_le)}`
  return ''
}

/** One change at a time waits or is rejected (D13). */
const changeable = (p: Pret) =>
  Number(p.reste) > 0 &&
  p.statut === 'validee' &&
  p.changements.every((c) => c.statut === 'validee')
</script>

<template>
  <Dialog
    :visible="pret !== null"
    modal
    :header="pret ? `${pret.nature_libelle} — ${pret.agent_nom}` : ''"
    :draggable="false"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="pret-detail"
    @update:visible="emit('close')"
  >
    <div v-if="pret" class="detail">
      <p v-if="pret.cause === 'deces'">
        <strong class="sy-num">{{ montant(pret.montant) }} USD</strong>, retenus avec le décompte
        final de l'agent.
        <span class="sy-muted">« {{ pret.motif }} »</span>
      </p>
      <p v-else>
        <strong class="sy-num">{{ montant(pret.montant) }} USD</strong> sur
        {{ pret.nombre_mois }} mois à partir {{ deMois(pret.premier_mois) }}, soit
        <span class="sy-num">{{ montant(pret.mensualite) }} USD</span> par mois.
        <span class="sy-muted">« {{ pret.motif }} »</span>
      </p>
      <p v-if="pret.banque_libelle" data-test="pret-banque">
        Dû à <strong>{{ pret.banque_libelle }}</strong> ({{ pret.cause_libelle?.toLowerCase()
        }}<template v-if="pret.reference">, référence {{ pret.reference }}</template>).
        <a
          v-if="pret.courrier"
          :href="courrierUrl(pret.id)"
          target="_blank"
          rel="noopener"
          data-test="pret-courrier-lien"
          >Ouvrir le courrier de la banque</a
        >
      </p>
      <dl class="sommes" data-test="pret-sommes">
        <div>
          <dt class="sy-muted">Retenu</dt>
          <dd class="sy-num">{{ montant(pret.retenu) }}</dd>
        </div>
        <div v-if="Number(pret.rembourse)">
          <dt class="sy-muted">Remboursé hors paie</dt>
          <dd class="sy-num">{{ montant(pret.rembourse) }}</dd>
        </div>
        <div v-if="pret.abandonne">
          <dt class="sy-muted">Non retenu</dt>
          <dd class="sy-num">{{ montant(pret.abandonne) }}</dd>
        </div>
        <div v-else>
          <dt class="sy-muted">Reste (USD)</dt>
          <dd class="sy-num">{{ montant(pret.reste) }}</dd>
        </div>
      </dl>

      <section>
        <h3>Retenues</h3>
        <Message v-if="error" severity="error" :closable="false">{{ error }}</Message>
        <table v-else-if="retenues?.length" class="table" data-test="pret-retenues">
          <thead>
            <tr>
              <th scope="col">Paie</th>
              <th scope="col" class="droite">Retenu (USD)</th>
              <th scope="col" class="droite">Reste (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in retenues" :key="r.mois">
              <td>
                {{ nomMois(r.mois) }}
                <span v-if="r.provisoire" class="sy-muted">(clôture en validation)</span>
              </td>
              <td class="droite sy-num">{{ montant(r.montant) }}</td>
              <td class="droite sy-num">{{ montant(r.reste) }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="sy-muted" data-test="pret-sans-retenue">
          {{ retenues ? 'Aucune retenue pour le moment.' : 'Chargement…' }}
        </p>
      </section>

      <section v-if="pret.changements.length">
        <h3>Changements</h3>
        <ul class="changements">
          <li v-for="c in pret.changements" :key="c.id" data-test="pret-changement">
            <div class="tete">
              <span>
                {{ c.genre_libelle }}<template v-if="texte(c)"> : {{ texte(c) }}</template>
              </span>
              <Tag :value="c.statut_libelle" :severity="statutOperationSeverity(c.statut)" />
              <Button
                v-if="peutSaisir && c.statut === 'rejetee'"
                label="Corriger"
                icon="pi pi-pencil"
                size="small"
                severity="secondary"
                outlined
                data-test="changement-corriger"
                @click="emit('corriger', c)"
              />
            </div>
            <div class="sy-muted petit">
              « {{ c.motif }} »<template v-if="c.auteur">, par {{ c.auteur }}</template>
            </div>
            <div v-if="c.motif_rejet" class="petit">Rejeté : « {{ c.motif_rejet }} »</div>
          </li>
        </ul>
      </section>

      <div v-if="peutSaisir && changeable(pret)" class="actions">
        <Button
          :label="pret.nature === 'avance' ? 'Changer l\'avance' : 'Changer le prêt'"
          icon="pi pi-pencil"
          severity="secondary"
          outlined
          data-test="pret-changer"
          @click="emit('changer')"
        />
      </div>
    </div>
  </Dialog>
</template>

<style scoped>
.detail {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.detail p,
.detail h3 {
  margin: 0;
}

.detail h3 {
  margin-bottom: var(--sy-space-2);
  font-size: 1rem;
}

.sommes {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2) var(--sy-space-5);
  margin: 0;
}

.sommes dt {
  font-size: 0.85rem;
}

.sommes dd {
  margin: 0;
  font-weight: 600;
}

.table {
  width: 100%;
  border-collapse: collapse;
}

.table th,
.table td {
  padding: var(--sy-space-2);
  border-bottom: 1px solid var(--sy-border);
  text-align: left;
}

.table .droite {
  text-align: right;
}

.changements {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.tete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.petit {
  font-size: 0.85rem;
}

.actions {
  display: flex;
  justify-content: flex-end;
}
</style>
