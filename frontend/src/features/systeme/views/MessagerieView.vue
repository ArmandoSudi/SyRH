<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import SelectButton from 'primevue/selectbutton'

import {
  enregistrerMessagerie,
  essayerMessagerie,
  fetchMessagerie,
  oublierMessagerie,
  type Essai,
  type Messagerie,
  type MessagerieSaisie,
  type Securite,
} from '@/features/systeme/api/messagerie'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * The mail account every email of SyRH leaves through (payslips by email D1 to D5, D14): the
 * payslips and the daily digest of the alerts. The password is typed, never shown again.
 */

const PORTS: Record<Securite, number> = { aucune: 25, starttls: 587, ssl: 465 }

const etat = ref<Messagerie | null>(null)
const chargement = ref<string | null>(null)
const hote = ref('')
const port = ref<number | null>(587)
const securite = ref<Securite>('starttls')
const utilisateur = ref('')
const motDePasse = ref('')
const effacer = ref(false)
const expediteurAdresse = ref('')
const expediteurNom = ref('')
const adresseEssai = ref('')
const errors = ref<FieldErrors>({})
const topError = ref<string | null>(null)
const enregistre = ref(false)
const essai = ref<Essai | null>(null)
const enCours = ref<'enregistrement' | 'essai' | 'oubli' | null>(null)

const defini = computed(() => Boolean(etat.value?.parametres?.mot_de_passe_defini))
const securites = computed(() => etat.value?.securites ?? [])

function remplir(m: Messagerie) {
  etat.value = m
  const p = m.parametres
  hote.value = p?.hote ?? ''
  port.value = p?.port ?? 587
  securite.value = p?.securite ?? 'starttls'
  utilisateur.value = p?.utilisateur ?? ''
  expediteurAdresse.value = p?.expediteur_adresse ?? ''
  expediteurNom.value = p?.expediteur_nom ?? ''
  motDePasse.value = ''
  effacer.value = false
  if (!adresseEssai.value) adresseEssai.value = m.adresse_essai
}

onMounted(async () => {
  try {
    remplir(await fetchMessagerie())
  } catch (e) {
    chargement.value = e instanceof Error ? e.message : String(e)
  }
})

/** A known port follows the security chosen; a port typed by hand stays. */
function choisirSecurite(nouvelle: Securite) {
  if (port.value === null || Object.values(PORTS).includes(port.value)) {
    port.value = PORTS[nouvelle]
  }
}

const saisie = (): MessagerieSaisie => ({
  hote: hote.value,
  port: port.value,
  securite: securite.value,
  utilisateur: utilisateur.value,
  mot_de_passe: effacer.value ? '' : motDePasse.value,
  effacer_mot_de_passe: effacer.value,
  expediteur_adresse: expediteurAdresse.value,
  expediteur_nom: expediteurNom.value,
})

async function tenter(quoi: 'enregistrement' | 'essai' | 'oubli', faire: () => Promise<void>) {
  if (enCours.value) return
  enCours.value = quoi
  errors.value = {}
  topError.value = null
  enregistre.value = false
  essai.value = null
  try {
    await faire()
  } catch (e) {
    if (e instanceof ApiError) {
      errors.value = e.fieldErrors
      const autres = messagesHorsChamps(e)
      topError.value = autres.length
        ? autres.join(' ')
        : Object.keys(e.fieldErrors).length
          ? null
          : e.message
    } else {
      topError.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    enCours.value = null
  }
}

const enregistrer = () =>
  tenter('enregistrement', async () => {
    remplir(await enregistrerMessagerie(saisie()))
    enregistre.value = true
  })

const essayer = () =>
  tenter('essai', async () => {
    essai.value = await essayerMessagerie(saisie(), adresseEssai.value)
  })

const oublier = () =>
  tenter('oubli', async () => {
    remplir(await oublierMessagerie())
  })

function quand(iso: string): string {
  return new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
}
</script>

<template>
  <section class="sy-card messagerie">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-envelope" aria-hidden="true" /></span>
        Messagerie
      </h2>
    </div>

    <p v-if="chargement" class="ko" data-test="messagerie-chargement">{{ chargement }}</p>
    <template v-else-if="etat">
      <p class="sy-muted intro">
        Le compte par lequel SyRH envoie ses messages : les bulletins de paie et le résumé quotidien
        des alertes. Demandez ces informations à l’administrateur de votre messagerie.
      </p>
      <p class="source" data-test="messagerie-source">
        <strong>En service :</strong> {{ etat.source_libelle }}.
        <span v-if="etat.parametres" class="sy-muted" data-test="messagerie-modifie">
          Modifiés le {{ quand(etat.parametres.modifie_le) }}
          <template v-if="etat.parametres.modifie_par">
            par {{ etat.parametres.modifie_par }}</template
          >.
        </span>
      </p>

      <form class="form" novalidate @submit.prevent="enregistrer">
        <Message v-if="topError" severity="error" :closable="false" data-test="messagerie-erreur">
          {{ topError }}
        </Message>

        <div class="rangee">
          <div class="champ large">
            <label for="messagerie-hote">Serveur <span aria-hidden="true">*</span></label>
            <InputText
              id="messagerie-hote"
              v-model="hote"
              placeholder="smtp.arptc.gouv.cd"
              autocomplete="off"
              :invalid="Boolean(errors.hote)"
              data-test="messagerie-hote"
            />
            <small v-for="m in errors.hote" :key="m" class="erreur">{{ m }}</small>
          </div>
          <div class="champ">
            <label for="messagerie-port">Port <span aria-hidden="true">*</span></label>
            <InputNumber
              v-model="port"
              input-id="messagerie-port"
              :use-grouping="false"
              :min="1"
              :max="65535"
              :invalid="Boolean(errors.port)"
              data-test="messagerie-port"
            />
            <small v-for="m in errors.port" :key="m" class="erreur">{{ m }}</small>
          </div>
        </div>

        <div class="champ">
          <span id="messagerie-securite" class="label">Sécurité</span>
          <SelectButton
            v-model="securite"
            :options="securites"
            option-label="libelle"
            option-value="valeur"
            :allow-empty="false"
            aria-labelledby="messagerie-securite"
            data-test="messagerie-securite"
            @update:model-value="choisirSecurite"
          />
          <small class="sy-muted">
            STARTTLS sur le port 587, SSL sur le port 465. « Aucune » envoie le mot de passe en
            clair : à réserver à un serveur du réseau de l’ARPTC.
          </small>
        </div>

        <div class="rangee">
          <div class="champ large">
            <label for="messagerie-utilisateur">Compte</label>
            <InputText
              id="messagerie-utilisateur"
              v-model="utilisateur"
              autocomplete="off"
              :invalid="Boolean(errors.utilisateur)"
              data-test="messagerie-utilisateur"
            />
            <small v-for="m in errors.utilisateur" :key="m" class="erreur">{{ m }}</small>
          </div>
          <div class="champ large">
            <label for="messagerie-mot-de-passe">Mot de passe</label>
            <Password
              v-model="motDePasse"
              input-id="messagerie-mot-de-passe"
              :feedback="false"
              toggle-mask
              :disabled="effacer"
              :placeholder="defini ? 'Enregistré, laisser vide pour le garder' : ''"
              :input-props="{ autocomplete: 'new-password' }"
              data-test="messagerie-mot-de-passe"
            />
            <small v-if="defini" class="sy-muted" data-test="messagerie-mot-de-passe-defini">
              Un mot de passe est enregistré, chiffré. Il n’est jamais affiché.
              <Button
                type="button"
                :label="effacer ? 'Le garder' : 'L’effacer'"
                link
                size="small"
                class="lien"
                data-test="messagerie-effacer"
                @click="effacer = !effacer"
              />
            </small>
            <small v-for="m in errors.mot_de_passe" :key="m" class="erreur">{{ m }}</small>
          </div>
        </div>

        <div class="rangee">
          <div class="champ large">
            <label for="messagerie-expediteur">
              Adresse de l’expéditeur <span aria-hidden="true">*</span>
            </label>
            <InputText
              id="messagerie-expediteur"
              v-model="expediteurAdresse"
              type="email"
              placeholder="paie@arptc.gouv.cd"
              :invalid="Boolean(errors.expediteur_adresse)"
              data-test="messagerie-expediteur"
            />
            <small v-for="m in errors.expediteur_adresse" :key="m" class="erreur">{{ m }}</small>
          </div>
          <div class="champ large">
            <label for="messagerie-nom">Nom de l’expéditeur</label>
            <InputText
              id="messagerie-nom"
              v-model="expediteurNom"
              placeholder="ARPTC — Ressources humaines"
              :invalid="Boolean(errors.expediteur_nom)"
              data-test="messagerie-nom"
            />
            <small v-for="m in errors.expediteur_nom" :key="m" class="erreur">{{ m }}</small>
          </div>
        </div>

        <div class="boutons">
          <Button
            type="submit"
            label="Enregistrer"
            icon="pi pi-check"
            :loading="enCours === 'enregistrement'"
            data-test="messagerie-enregistrer"
          />
          <Button
            v-if="etat.parametres"
            type="button"
            label="Revenir aux réglages du serveur"
            severity="secondary"
            text
            :loading="enCours === 'oubli'"
            data-test="messagerie-oublier"
            @click="oublier"
          />
        </div>
        <Message
          v-if="enregistre"
          severity="success"
          :closable="false"
          data-test="messagerie-enregistre"
        >
          Enregistré : les prochains messages partent par ce compte.
        </Message>
      </form>

      <div class="essai">
        <h3>Envoyer un message d’essai</h3>
        <p class="sy-muted">Avec les réglages ci-dessus, enregistrés ou non.</p>
        <div class="rangee bas">
          <div class="champ large">
            <label for="messagerie-adresse-essai">Destinataire</label>
            <InputText
              id="messagerie-adresse-essai"
              v-model="adresseEssai"
              type="email"
              :invalid="Boolean(errors.adresse)"
              data-test="messagerie-adresse-essai"
            />
            <small v-for="m in errors.adresse" :key="m" class="erreur">{{ m }}</small>
          </div>
          <Button
            type="button"
            label="Envoyer l’essai"
            icon="pi pi-send"
            severity="secondary"
            outlined
            :loading="enCours === 'essai'"
            data-test="messagerie-essayer"
            @click="essayer"
          />
        </div>
        <Message
          v-if="essai"
          :severity="essai.envoye ? 'success' : 'error'"
          :closable="false"
          data-test="messagerie-resultat"
        >
          {{ essai.message }}
        </Message>
      </div>
    </template>
    <p v-else class="sy-muted">Chargement…</p>
  </section>
</template>

<style scoped>
.messagerie {
  max-width: 48rem;
}

.intro,
.source {
  margin: 0 0 var(--sy-space-4);
}

.form,
.essai {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.essai {
  margin-top: var(--sy-space-6);
  padding-top: var(--sy-space-4);
  border-top: 1px solid var(--sy-border);
}

.essai h3,
.essai p {
  margin: 0;
}

.rangee {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-4);
}

.rangee.bas {
  align-items: flex-end;
}

.champ {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  min-width: 8rem;
}

.champ.large {
  flex: 1 1 16rem;
}

.champ label,
.label {
  font-size: 0.85rem;
  font-weight: 500;
}

.champ :deep(.p-password),
.champ :deep(.p-password-input),
.champ :deep(.p-inputnumber) {
  width: 100%;
}

.lien {
  padding: 0;
  font-size: inherit;
}

.erreur,
.ko {
  color: var(--sy-danger);
}

.boutons {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
}
</style>
