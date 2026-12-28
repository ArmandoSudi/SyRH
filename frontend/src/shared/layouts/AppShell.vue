<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import InputText from 'primevue/inputtext'

import ThemeToggle from '@/shared/ui/ThemeToggle.vue'
import InactiviteGarde from '@/features/auth/components/InactiviteGarde.vue'
import UserMenu from '@/features/auth/components/UserMenu.vue'
import AlertesCloche from '@/features/alertes/components/AlertesCloche.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import AccessDenied from '@/shared/layouts/AccessDenied.vue'
import { MODULE_PERMISSIONS, RECOIT_ALERTES } from '@/shared/utils/modules'
import { useValidationsStore } from '@/features/validations/stores/validations'

interface NavItem {
  to: string
  label: string
  icon: string
  /** Permission needed to see the entry; none means every signed-in user. */
  permission?: string
  /** A count shown next to the label (validation workflow D20). */
  badge?: () => number
}

const mainNav: NavItem[] = [
  { to: '/', label: 'Tableau de bord', icon: 'pi pi-home' },
  { to: '/agents', label: 'Agents', icon: 'pi pi-users', permission: MODULE_PERMISSIONS.agents },
  {
    to: '/agents/pieces',
    label: 'Pièces des agents',
    icon: 'pi pi-folder-open',
    permission: MODULE_PERMISSIONS.agents,
  },
  {
    to: '/agents/absences',
    label: 'Absences',
    icon: 'pi pi-calendar-minus',
    permission: MODULE_PERMISSIONS.agents,
  },
  {
    to: '/agents/heures-sup',
    label: 'Heures supplémentaires',
    icon: 'pi pi-clock',
    permission: MODULE_PERMISSIONS.agents,
  },
  {
    to: '/agents/conges',
    label: 'Planning des congés',
    icon: 'pi pi-sun',
    permission: MODULE_PERMISSIONS.agents,
  },
  {
    to: '/agents/absences-paie',
    label: 'Relevé pour la paie',
    icon: 'pi pi-file-check',
    permission: 'agents.view_absences_paie',
  },
  {
    to: '/agents/retraites',
    label: 'Retraites',
    icon: 'pi pi-calendar-clock',
    permission: MODULE_PERMISSIONS.agents,
  },
  {
    to: '/stagiaires',
    label: 'Stagiaires',
    icon: 'pi pi-id-card',
    permission: MODULE_PERMISSIONS.agents,
  },
  {
    to: '/journaliers',
    label: 'Journaliers',
    icon: 'pi pi-hammer',
    permission: MODULE_PERMISSIONS.agents,
  },
  { to: '/listes', label: 'Listes', icon: 'pi pi-table', permission: MODULE_PERMISSIONS.agents },
  {
    to: '/validations',
    label: 'Validations',
    icon: 'pi pi-check-square',
    permission: MODULE_PERMISSIONS.agents,
    badge: () => validations.aValider,
  },
  { to: '/alertes', label: 'Alertes', icon: 'pi pi-bell', permission: RECOIT_ALERTES },
  {
    to: '/carriere',
    label: 'Carrière',
    icon: 'pi pi-briefcase',
    permission: MODULE_PERMISSIONS.carriere,
  },
  {
    to: '/personnel',
    label: 'Présences',
    icon: 'pi pi-calendar',
    permission: MODULE_PERMISSIONS.personnel,
  },
  { to: '/paie', label: 'Paie', icon: 'pi pi-wallet', permission: MODULE_PERMISSIONS.paie },
  { to: '/social', label: 'Social', icon: 'pi pi-heart', permission: MODULE_PERMISSIONS.social },
  {
    to: '/formation',
    label: 'Formation',
    icon: 'pi pi-graduation-cap',
    permission: MODULE_PERMISSIONS.formation,
  },
]

const adminNav: NavItem[] = [
  {
    to: '/referentiels',
    label: 'Référentiels',
    icon: 'pi pi-sliders-h',
    permission: MODULE_PERMISSIONS.referentiels,
  },
  {
    to: '/audit',
    label: "Journal d'audit",
    icon: 'pi pi-history',
    permission: MODULE_PERMISSIONS.audit,
  },
  {
    to: '/messagerie',
    label: 'Messagerie',
    icon: 'pi pi-envelope',
    permission: MODULE_PERMISSIONS.systeme,
  },
  {
    to: '/systeme',
    label: 'Système',
    icon: 'pi pi-server',
    permission: MODULE_PERMISSIONS.systeme,
  },
  { to: '/design', label: 'Design', icon: 'pi pi-palette', permission: MODULE_PERMISSIONS.systeme },
]

const route = useRoute()
const auth = useAuthStore()
const validations = useValidationsStore()

// The menu's count of operations to validate, refreshed on each page change.
watch(
  () => [route.fullPath, auth.can(MODULE_PERMISSIONS.agents)] as const,
  ([, agents]) => {
    if (agents) void validations.rafraichir()
  },
  { immediate: true },
)

// Only the modules the user may open; the API refuses the others on its own.
const visibleMain = computed(() => mainNav.filter((item) => auth.can(item.permission)))
const visibleAdmin = computed(() => adminNav.filter((item) => auth.can(item.permission)))
const allowed = computed(() => auth.can(route.meta.permission))
const title = computed(() => (route.meta.title as string | undefined) ?? 'SyRH')

// Entrée opens the agent list filtered on the text, from any page (agent list D16).
const router = useRouter()
const recherche = ref('')
function rechercher() {
  const q = recherche.value.trim()
  void router.push({ path: '/agents', query: q ? { q } : {} })
}
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <RouterLink to="/" class="brand" aria-label="SyRH, accueil">
        <span class="mark" aria-hidden="true">S</span>
        <span class="wordmark">SyRH</span>
      </RouterLink>

      <nav aria-label="Navigation principale">
        <RouterLink v-for="item in visibleMain" :key="item.to" :to="item.to" :title="item.label">
          <i :class="item.icon" aria-hidden="true" />
          <span>{{ item.label }}</span>
          <span
            v-if="item.badge && item.badge() > 0"
            class="badge"
            :aria-label="`${item.badge()} à valider`"
            data-test="menu-badge"
            >{{ item.badge() }}</span
          >
        </RouterLink>

        <template v-if="visibleAdmin.length">
          <p class="group">Administration</p>
          <RouterLink v-for="item in visibleAdmin" :key="item.to" :to="item.to" :title="item.label">
            <i :class="item.icon" aria-hidden="true" />
            <span>{{ item.label }}</span>
          </RouterLink>
        </template>
      </nav>
    </aside>

    <div class="main">
      <header class="topbar">
        <h1>{{ title }}</h1>
        <label v-if="auth.can(MODULE_PERMISSIONS.agents)" class="search">
          <i class="pi pi-search" aria-hidden="true" />
          <InputText
            v-model="recherche"
            placeholder="Rechercher un agent…"
            aria-label="Rechercher un agent"
            data-test="topbar-search"
            @keydown.enter="rechercher"
          />
        </label>
        <ThemeToggle />
        <AlertesCloche v-if="auth.can(RECOIT_ALERTES)" />
        <UserMenu />
        <InactiviteGarde />
      </header>

      <!-- Without the module's permission the URL stays as typed; only the page changes. -->
      <RouterView v-if="allowed" />
      <AccessDenied v-else />
    </div>
  </div>
</template>

<style scoped>
.shell {
  display: grid;
  grid-template-columns: 15.5rem minmax(0, 1fr);
  min-height: 100vh;
}

/* --- Sidebar ---------------------------------------------------------- */

.sidebar {
  position: sticky;
  top: 0;
  align-self: start;
  height: 100vh;
  overflow-y: auto;
  padding: var(--sy-space-5) var(--sy-space-4);
  background: var(--sy-surface);
  border-right: 1px solid var(--sy-border);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--sy-space-3);
  padding: 0 var(--sy-space-2);
  margin-bottom: var(--sy-space-5);
  text-decoration: none;
}

.mark {
  display: grid;
  place-items: center;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: var(--sy-radius-sm);
  background: var(--sy-lime);
  color: var(--sy-on-lime);
  font-weight: 800;
}

.wordmark {
  font-size: 1.25rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

nav a {
  display: flex;
  align-items: center;
  gap: var(--sy-space-3);
  padding: 0.6rem 0.85rem;
  border-radius: var(--sy-radius-pill);
  color: var(--sy-muted);
  font-size: 0.93rem;
  font-weight: 500;
  text-decoration: none;
}

nav a:hover {
  background: var(--sy-surface-2);
  color: var(--sy-text);
}

nav a.router-link-exact-active {
  background: var(--sy-inverse);
  color: var(--sy-on-inverse);
}

nav a .badge {
  display: inline-grid;
  place-items: center;
  min-width: 1.35rem;
  height: 1.35rem;
  margin-left: auto;
  padding: 0 0.35rem;
  border-radius: var(--sy-radius-pill);
  background: var(--sy-lime);
  color: var(--sy-on-lime);
  font-size: 0.72rem;
  font-weight: 700;
}

.group {
  margin: var(--sy-space-5) 0 var(--sy-space-2);
  padding: 0 0.85rem;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--sy-muted);
}

/* --- Main column ------------------------------------------------------ */

.main {
  padding: var(--sy-space-5) var(--sy-space-6) var(--sy-space-6);
  min-width: 0;
}

.topbar {
  display: flex;
  align-items: center;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-5);
}

.topbar h1 {
  flex: 1;
  font-size: 1.6rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.search {
  position: relative;
  display: flex;
  align-items: center;
}

.search i {
  position: absolute;
  left: 0.9rem;
  color: var(--sy-muted);
  font-size: 0.85rem;
  pointer-events: none;
}

.search :deep(input) {
  width: 16rem;
  padding-left: 2.4rem;
  border-radius: var(--sy-radius-pill);
}

/* --- Narrow screens: the sidebar becomes an icon rail ------------------ */

/* Printing shows the page only (agent summary page D11). */
@media print {
  .shell {
    display: block;
    min-height: 0;
  }

  .sidebar,
  .topbar {
    display: none;
  }

  .main {
    padding: 0;
  }
}

@media (max-width: 1000px) {
  .shell {
    grid-template-columns: 4.5rem minmax(0, 1fr);
  }

  .sidebar {
    padding-inline: var(--sy-space-3);
  }

  .brand {
    justify-content: center;
    padding: 0;
  }

  .wordmark,
  nav a span,
  .group {
    display: none;
  }

  nav a {
    position: relative;
    justify-content: center;
    padding: 0.75rem 0;
  }

  /* The count stays visible on the narrow menu, over the icon's corner. */
  nav a .badge {
    display: inline-grid;
    position: absolute;
    top: 0.15rem;
    right: 0.35rem;
    min-width: 1.1rem;
    height: 1.1rem;
    font-size: 0.65rem;
  }

  .main {
    padding-inline: var(--sy-space-4);
  }

  .search {
    display: none;
  }
}
</style>
