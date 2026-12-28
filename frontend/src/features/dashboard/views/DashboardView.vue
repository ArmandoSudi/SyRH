<script setup lang="ts">
import { computed } from 'vue'
import Message from 'primevue/message'
import { RouterLink } from 'vue-router'

import MesAlertesCard from '@/features/alertes/components/MesAlertesCard.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import {
  fetchAbsenteisme,
  fetchDepenses,
  fetchEffectif,
  fetchMasseSalariale,
} from '@/features/dashboard/api/pilotage'
import BlocChiffres from '@/features/dashboard/components/BlocChiffres.vue'
import EffectifBloc from '@/features/dashboard/components/EffectifBloc.vue'
import { montant } from '@/features/paie/api/calcul'
import ColonnesMois from '@/shared/ui/ColonnesMois.vue'
import { MODULE_PERMISSIONS, RECOIT_ALERTES } from '@/shared/utils/modules'

/** The home page: one's alerts, then the figures of the modules one opens (TRA-08). */
const auth = useAuthStore()
const voit = computed(() => ({
  effectif: auth.can(MODULE_PERMISSIONS.agents),
  absenteisme: auth.can(MODULE_PERMISSIONS.personnel),
  masse: auth.can('paie.view_calcul'),
  soins: auth.can(MODULE_PERMISSIONS.social),
}))
const usd = (valeur: number) => `${montant(String(valeur))} USD`
const taux = (valeur: number) => `${valeur.toLocaleString('fr-FR')} %`
</script>

<template>
  <div class="dashboard">
    <Message v-if="!auth.hasProfile" severity="warn" :closable="false" data-test="no-profile">
      Aucun profil ne vous est attribué. Contactez l'administrateur du système.
    </Message>

    <MesAlertesCard v-if="auth.can(RECOIT_ALERTES)" />

    <BlocChiffres
      v-if="voit.effectif"
      v-slot="{ donnees }"
      titre="Effectif"
      icone="pi pi-users"
      :lire="fetchEffectif"
    >
      <EffectifBloc :effectif="donnees" />
    </BlocChiffres>

    <div v-if="voit.absenteisme || voit.masse || voit.soins" class="mois">
      <BlocChiffres
        v-if="voit.masse"
        v-slot="{ donnees }"
        titre="Masse salariale"
        icone="pi pi-wallet"
        :lire="fetchMasseSalariale"
      >
        <article class="sy-card" data-test="masse">
          <h2 class="sy-card-title">
            <span class="sy-icon"><i class="pi pi-wallet" aria-hidden="true" /></span>
            Masse salariale
          </h2>
          <p v-if="!donnees.mois.length" class="sy-muted">Aucun mois clôturé.</p>
          <ColonnesMois v-else :mois="donnees.mois" label="Masse salariale" :ecrire="usd" />
          <p class="sy-muted note">
            Mois clôturés : bruts, avantages et cotisations de l'ARPTC.
            <RouterLink to="/paie">Ouvrir la paie</RouterLink>
          </p>
        </article>
      </BlocChiffres>

      <BlocChiffres
        v-if="voit.absenteisme"
        v-slot="{ donnees }"
        titre="Absentéisme"
        icone="pi pi-calendar-minus"
        :lire="fetchAbsenteisme"
      >
        <article class="sy-card" data-test="absenteisme">
          <h2 class="sy-card-title">
            <span class="sy-icon"><i class="pi pi-calendar-minus" aria-hidden="true" /></span>
            Absentéisme
          </h2>
          <ColonnesMois :mois="donnees.mois" label="Taux d'absentéisme" :ecrire="taux" />
          <p class="sy-muted note">
            Part des jours attendus. Le mois en cours s'arrête à aujourd'hui.
            <RouterLink to="/personnel">Ouvrir les présences</RouterLink>
          </p>
        </article>
      </BlocChiffres>

      <BlocChiffres
        v-if="voit.soins"
        v-slot="{ donnees }"
        titre="Dépenses médicales"
        icone="pi pi-heart"
        :lire="fetchDepenses"
      >
        <article class="sy-card" data-test="soins">
          <h2 class="sy-card-title">
            <span class="sy-icon"><i class="pi pi-heart" aria-hidden="true" /></span>
            Dépenses médicales
          </h2>
          <p v-if="!donnees.devises.length" class="sy-muted">Aucune facture validée sur 12 mois.</p>
          <div v-for="d in donnees.devises" :key="d.devise" class="devise">
            <p class="sy-muted note">12 mois : {{ montant(String(d.total)) }} {{ d.devise }}</p>
            <ColonnesMois
              :mois="d.mois"
              :label="`Dépenses médicales en ${d.devise}`"
              :ecrire="(n) => `${montant(String(n))} ${d.devise}`"
            />
          </div>
          <p class="sy-muted note">
            Factures validées.
            <RouterLink to="/social">Ouvrir Social</RouterLink>
          </p>
        </article>
      </BlocChiffres>
    </div>
  </div>
</template>

<style scoped>
.dashboard {
  display: grid;
  gap: var(--sy-space-4);
}

.mois {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 19rem), 1fr));
  gap: var(--sy-space-4);
}

.sy-card-title {
  margin-bottom: var(--sy-space-4);
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}

.devise + .devise {
  margin-top: var(--sy-space-5);
}
</style>
