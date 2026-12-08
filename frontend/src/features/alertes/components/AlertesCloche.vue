<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { echeanceEnMots, personne, type Alerte } from '@/features/alertes/api/alertes'
import { useAlertesStore } from '@/features/alertes/stores/alertes'
import { formatDate } from '@/shared/utils/dates'

/**
 * The header's bell (notifications D5): the count of unseen open alerts and a panel with the
 * ten latest. Shown to the users who receive alerts; refreshed on each page change and every
 * five minutes.
 */
const RAFRAICHIR_MS = 5 * 60 * 1000

const store = useAlertesStore()
const route = useRoute()
const router = useRouter()
const ouvert = ref(false)
const chargement = ref(false)
const erreur = ref<string | null>(null)
const racine = ref<HTMLElement | null>(null)

const badge = computed(() => (store.nouvelles > 9 ? '9+' : String(store.nouvelles)))
const libelle = computed(() =>
  store.nouvelles > 0
    ? `Notifications : ${store.nouvelles} nouvelle(s) alerte(s)`
    : 'Notifications : aucune nouvelle alerte',
)

watch(
  () => route.fullPath,
  () => {
    ouvert.value = false
    void store.rafraichir()
  },
  { immediate: true },
)

let minuterie: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  minuterie = setInterval(() => void store.rafraichir(), RAFRAICHIR_MS)
  document.addEventListener('click', clicDehors)
})
onBeforeUnmount(() => {
  clearInterval(minuterie)
  document.removeEventListener('click', clicDehors)
})

function clicDehors(event: MouseEvent) {
  if (ouvert.value && racine.value && !racine.value.contains(event.target as Node)) {
    ouvert.value = false
  }
}

async function basculer() {
  ouvert.value = !ouvert.value
  if (!ouvert.value) return
  chargement.value = true
  erreur.value = null
  try {
    await store.chargerRecentes()
  } catch (e) {
    erreur.value = e instanceof Error ? e.message : String(e)
  } finally {
    chargement.value = false
  }
}

async function ouvrir(alerte: Alerte) {
  ouvert.value = false
  try {
    await store.vue(alerte)
  } finally {
    void router.push('/alertes')
  }
}

async function toutVu() {
  await store.toutVu()
}
</script>

<template>
  <div ref="racine" class="cloche" @keydown.escape="ouvert = false">
    <button
      type="button"
      class="round"
      :aria-label="libelle"
      :title="libelle"
      :aria-expanded="ouvert"
      aria-haspopup="true"
      data-test="cloche"
      @click="basculer"
    >
      <i class="pi pi-bell" aria-hidden="true" />
      <span v-if="store.nouvelles > 0" class="badge" data-test="cloche-badge">{{ badge }}</span>
    </button>

    <div
      v-if="ouvert"
      class="panneau"
      role="dialog"
      aria-label="Alertes récentes"
      data-test="cloche-panneau"
    >
      <div class="entete">
        <strong>Alertes</strong>
        <button
          v-if="store.nouvelles > 0"
          type="button"
          class="lien"
          data-test="cloche-tout-vu"
          @click="toutVu"
        >
          Tout marquer comme vu
        </button>
      </div>
      <p v-if="chargement" class="sy-muted vide">Chargement…</p>
      <p v-else-if="erreur" class="vide" data-test="cloche-erreur">
        Les alertes n'ont pas pu être chargées : {{ erreur }}
      </p>
      <p v-else-if="store.recentes.length === 0" class="sy-muted vide" data-test="cloche-vide">
        Aucune alerte ouverte.
      </p>
      <ul v-else>
        <li v-for="alerte in store.recentes" :key="alerte.id">
          <button
            type="button"
            class="alerte"
            :class="{ nouvelle: alerte.nouvelle }"
            data-test="cloche-alerte"
            @click="ouvrir(alerte)"
          >
            <span class="ligne">
              <span v-if="alerte.nouvelle" class="point" aria-label="Nouvelle" />
              <strong>{{ alerte.type_nom }}</strong>
              <span class="sy-muted quand"
                >{{ formatDate(alerte.echeance) }} ·
                {{ echeanceEnMots(alerte.jours_restants) }}</span
              >
            </span>
            <span class="sy-muted">{{ personne(alerte).numero }} {{ personne(alerte).nom }}</span>
            <span class="sy-muted objet">{{ alerte.objet_libelle }}</span>
          </button>
        </li>
      </ul>
      <RouterLink to="/alertes" class="tout" data-test="cloche-voir-tout" @click="ouvert = false">
        Voir toutes les alertes
      </RouterLink>
    </div>
  </div>
</template>

<style scoped>
.cloche {
  position: relative;
}

.round {
  position: relative;
  display: grid;
  place-items: center;
  flex: none;
  width: 2.5rem;
  height: 2.5rem;
  border-radius: 50%;
  border: 1px solid var(--sy-border);
  background: var(--sy-surface);
  color: var(--sy-text);
  cursor: pointer;
}

.round:hover {
  background: var(--sy-surface-2);
}

.badge {
  position: absolute;
  top: -0.3rem;
  right: -0.3rem;
  min-width: 1.25rem;
  height: 1.25rem;
  padding: 0 0.3rem;
  border-radius: 999px;
  background: var(--p-red-500);
  color: #fff;
  font-size: 0.7rem;
  font-weight: 600;
  line-height: 1.25rem;
  text-align: center;
}

.panneau {
  position: absolute;
  right: 0;
  top: calc(100% + var(--sy-space-2));
  z-index: 20;
  width: min(24rem, calc(100vw - 2rem));
  max-height: min(32rem, 80vh);
  overflow-y: auto;
  padding: var(--sy-space-3);
  background: var(--sy-surface);
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-lg);
  box-shadow: 0 0.5rem 1.5rem rgb(0 0 0 / 0.15);
}

.entete {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--sy-space-2);
}

ul {
  list-style: none;
  margin: 0;
  padding: 0;
}

.alerte {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  width: 100%;
  padding: var(--sy-space-2);
  border: none;
  border-radius: 0.5rem;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.alerte:hover {
  background: var(--sy-surface-2);
}

.alerte.nouvelle {
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
}

.ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.point {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: var(--p-red-500);
}

.quand,
.objet {
  font-size: 0.85rem;
}

.lien {
  border: none;
  background: none;
  color: var(--sy-text);
  font: inherit;
  font-size: 0.85rem;
  cursor: pointer;
  text-decoration: underline;
}

.vide {
  margin: var(--sy-space-2) 0;
}

.tout {
  display: block;
  margin-top: var(--sy-space-2);
  text-align: center;
  color: inherit;
}

/* Phone width: the bell is not at the screen's edge, so the panel spans the screen instead of
   hanging from it. */
@media (max-width: 600px) {
  .panneau {
    position: fixed;
    top: 4.5rem;
    left: var(--sy-space-3);
    right: var(--sy-space-3);
    width: auto;
  }
}
</style>
