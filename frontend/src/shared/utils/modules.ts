/**
 * Which permission opens which SyRH module.
 *
 * Mirrors apps/accounts/roles.py on the backend. Routes (meta.permission) and
 * the side menu both read this map, so a module is shown and opened under the
 * same rule. Hiding is a convenience: the API checks access on its own.
 */
export const MODULE_PERMISSIONS = {
  agents: 'accounts.access_agents',
  carriere: 'accounts.access_carriere',
  personnel: 'accounts.access_personnel',
  paie: 'accounts.access_paie',
  social: 'accounts.access_social',
  formation: 'accounts.access_formation',
  referentiels: 'accounts.access_referentiels',
  systeme: 'accounts.access_systeme',
  audit: 'accounts.access_audit',
} as const

export type ModuleKey = keyof typeof MODULE_PERMISSIONS

/**
 * Not a Django permission: whether the user is in a recipient group of an alert type
 * (alert engine D18), read from `recoit_alertes` on /api/auth/me/. The auth store's can()
 * answers it, so routes and the menu use it like a permission.
 */
export const RECOIT_ALERTES = 'alertes.recevoir'
