<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'

import { ApiError } from '@/shared/utils/http'
import ThemeToggle from '@/shared/ui/ThemeToggle.vue'
import { safeRedirect, versAdmin } from '@/router/guards'
import type { Etape } from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref<string | null>(null)

const etape = ref<Etape | null>(null)
const code = ref('')
const inactif = ref(route.query.inactif !== undefined)

/** Back to the user name and password. */
function recommencer() {
  etape.value = null
  code.value = ''
  password.value = ''
}

const vFocus = { mounted: (champ: HTMLElement) => champ.focus() }

async function submit() {
  if (loading.value) return
  loading.value = true
  error.value = null
  inactif.value = false
  try {
    if (etape.value) await auth.loginCode(code.value)
    else etape.value = await auth.login(username.value, password.value)
    if (auth.isAuthenticated) {
      const suite = safeRedirect(route.query.redirect)
      if (!versAdmin(suite)) await router.replace(suite)
    }
  } catch (e) {
    code.value = ''
    const perdue = e instanceof ApiError && (e.body as { etape?: string } | undefined)?.etape
    if (!etape.value || perdue) recommencer()
    error.value =
      e instanceof ApiError && e.status === 400
        ? e.message
        : 'Connexion impossible pour le moment. Réessayez dans un instant.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="page">
    <div class="theme"><ThemeToggle /></div>

    <section class="sy-card panel">
      <div class="brand">
        <span class="mark" aria-hidden="true">S</span>
        <span class="wordmark">SyRH</span>
      </div>
      <h1>{{ etape ? 'Vérification' : 'Connexion' }}</h1>
      <p v-if="!etape" class="sy-muted intro">
        Système de gestion des ressources humaines de l'ARPTC.
      </p>

      <form novalidate @submit.prevent="submit">
        <Message v-if="error" severity="error" :closable="false" data-test="error">
          {{ error }}
        </Message>
        <Message v-if="inactif" severity="info" :closable="false" data-test="inactif">
          Vous avez été déconnecté après une période d'inactivité.
        </Message>

        <template v-if="etape">
          <template v-if="etape.etape === 'activation'">
            <p>
              Votre profil demande un second contrôle. Installez une application d'authentification
              sur votre téléphone, par exemple Google Authenticator ou Microsoft Authenticator, puis
              scannez ce code.
            </p>
            <!-- White around the code, in the dark theme too: a phone needs it. -->
            <svg
              class="qr"
              :viewBox="`-4 -4 ${etape.qr.cote + 8} ${etape.qr.cote + 8}`"
              role="img"
              aria-label="Code QR à scanner"
              data-test="qr"
            >
              <rect x="-4" y="-4" width="100%" height="100%" fill="#fff" />
              <path :d="etape.qr.trace" fill="#000" shape-rendering="crispEdges" />
            </svg>
            <p class="sy-muted cle">
              Ou saisissez cette clé : <code data-test="secret">{{ etape.secret }}</code>
            </p>
          </template>
          <div class="field">
            <label for="code">Code à 6 chiffres de votre application</label>
            <InputText
              id="code"
              v-model="code"
              v-focus
              name="code"
              autocomplete="one-time-code"
              inputmode="numeric"
              maxlength="7"
              fluid
              required
            />
          </div>
          <Button
            type="submit"
            label="Vérifier"
            severity="contrast"
            :loading="loading"
            :disabled="loading || code.replace(/\s/g, '').length !== 6"
            fluid
          />
          <Button
            label="Recommencer"
            severity="secondary"
            text
            data-test="recommencer"
            @click="recommencer"
          />
        </template>

        <template v-else>
          <div class="field">
            <label for="username">Identifiant</label>
            <InputText
              id="username"
              v-model="username"
              name="username"
              autocomplete="username"
              autocapitalize="none"
              spellcheck="false"
              autofocus
              fluid
              required
            />
          </div>

          <div class="field">
            <label for="password">Mot de passe</label>
            <Password
              v-model="password"
              input-id="password"
              name="password"
              :input-props="{ autocomplete: 'current-password', required: true }"
              :feedback="false"
              toggle-mask
              fluid
            />
          </div>

          <Button
            type="submit"
            label="Se connecter"
            severity="contrast"
            :loading="loading"
            :disabled="loading || !username || !password"
            fluid
          />
        </template>
      </form>

      <p class="sy-muted help">
        {{ etape ? 'Téléphone perdu ou remplacé ?' : 'Mot de passe oublié ?' }}
        Adressez-vous à l'administrateur du système.
      </p>
    </section>
  </main>
</template>

<style scoped>
.page {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 100vh;
  padding: var(--sy-space-6) var(--sy-space-4);
}

.theme {
  position: absolute;
  top: var(--sy-space-4);
  right: var(--sy-space-4);
}

.panel {
  width: 100%;
  max-width: 25rem;
  padding: var(--sy-space-6);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-5);
}

.mark {
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  border-radius: var(--sy-radius-sm);
  background: var(--sy-lime);
  color: var(--sy-on-lime);
  font-weight: 800;
}

.wordmark {
  font-size: 1.35rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

h1 {
  font-size: 1.6rem;
}

.intro {
  margin-top: var(--sy-space-1);
}

form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
  margin-top: var(--sy-space-5);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
}

label {
  font-size: 0.9rem;
  font-weight: 600;
}

.qr {
  align-self: center;
  width: 13rem;
  border-radius: var(--sy-radius-sm);
}

.cle {
  margin: 0;
  font-size: 0.85rem;
}

.cle code {
  overflow-wrap: anywhere;
}

.help {
  margin-top: var(--sy-space-5);
  font-size: 0.85rem;
  text-align: center;
}

@media (max-width: 420px) {
  .panel {
    padding: var(--sy-space-5);
  }
}
</style>
