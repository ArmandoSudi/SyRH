<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'

import { fetchMe } from '@/features/auth/api/auth'
import { useAuthStore } from '@/features/auth/stores/auth'
import { LOGIN_PATH } from '@/router/guards'

/**
 * Signs out after a time without a gesture, warned one minute before (hardening D8). The server ends
 * the session on its own; while the user works on a long form without asking it anything, the page
 * tells it so. The gestures are shared by the tabs.
 */
const CLE = 'syrh-activite'
const AVERTIR_MS = 60_000
const SIGNALER_MS = 5 * 60_000
const GESTES = ['pointerdown', 'pointermove', 'keydown', 'wheel'] as const

const auth = useAuthStore()
const router = useRouter()
const limite = computed(() => (auth.user?.inactivite ?? 30) * 60_000)
const reste = ref(Infinity)
const averti = computed(() => reste.value <= AVERTIR_MS)
let signale = Date.now()
let minuterie: ReturnType<typeof setInterval> | undefined

let ici = Date.now()
/** The last gesture, in this tab or another; a browser may refuse the storage. */
const derniere = () => Math.max(ici, Number(window.localStorage?.getItem(CLE)) || 0)
function noter(instant: number) {
  ici = instant
  window.localStorage?.setItem(CLE, String(instant))
}

function geste() {
  const maintenant = Date.now()
  // Past the limit, a gesture comes too late: the next tick signs out.
  if (maintenant - derniere() >= limite.value) return
  if (averti.value || maintenant - derniere() > 1000) {
    noter(maintenant)
    reste.value = limite.value
  }
  if (maintenant - signale > SIGNALER_MS) {
    signale = maintenant
    fetchMe().catch(() => undefined)
  }
}

async function compter() {
  reste.value = limite.value - (Date.now() - derniere())
  if (reste.value > 0) return
  clearInterval(minuterie)
  const { fullPath } = router.currentRoute.value
  await auth.logout().catch(() => auth.clear())
  const suite = fullPath === '/' ? {} : { redirect: fullPath }
  await router.push({ path: LOGIN_PATH, query: { ...suite, inactif: '' } })
}

onMounted(() => {
  noter(Date.now())
  for (const nom of GESTES) window.addEventListener(nom, geste, { passive: true })
  minuterie = setInterval(() => void compter(), 1000)
})
onBeforeUnmount(() => {
  clearInterval(minuterie)
  for (const nom of GESTES) window.removeEventListener(nom, geste)
})
</script>

<template>
  <Dialog
    :visible="averti"
    modal
    :closable="false"
    header="Êtes-vous toujours là ?"
    :style="{ width: '26rem' }"
    data-test="inactivite"
  >
    <p>
      Sans activité, vous serez déconnecté dans
      <strong class="sy-num">{{ Math.max(0, Math.ceil(reste / 1000)) }} s</strong>. Ce qui n'est pas
      enregistré sera perdu.
    </p>
    <template #footer>
      <Button label="Rester connecté" severity="contrast" autofocus @click="geste" />
    </template>
  </Dialog>
</template>
