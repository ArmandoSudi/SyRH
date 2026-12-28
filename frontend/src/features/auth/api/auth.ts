import { request } from '@/shared/utils/http'

export interface User {
  id: number
  username: string
  first_name: string
  last_name: string
  email: string
  /** Names of the user's profiles (Django groups), sorted. */
  groups: string[]
  /** Every permission the user holds, as "app_label.codename", sorted. */
  permissions: string[]
  /** The agent this account stands for, which places it in the validation circuit. */
  agent: { id: number; matricule: string; nom: string } | null
  /** In a recipient group of an alert type: the « Alertes » page opens (alert engine D18). */
  recoit_alertes: boolean
  /** The daily email digest of new alerts (notifications D10), on by default. */
  resume_quotidien: boolean
  /** The minutes without a gesture before the page signs out (hardening D8). */
  inactivite: number
}

/** What a sensitive account owes after its password (hardening D3): the code of its phone, or
 * first the set-up of the phone. */
export type Etape =
  { etape: 'code' } | { etape: 'activation'; secret: string; qr: { cote: number; trace: string } }

/** What a user changes for themself on « Mes préférences ». */
export interface Preferences {
  resume_quotidien: boolean
}

export function login(username: string, password: string): Promise<User | Etape> {
  return request('/api/auth/login/', { method: 'POST', body: { username, password } })
}

export function loginCode(code: string): Promise<User> {
  return request<User>('/api/auth/login/code/', { method: 'POST', body: { code } })
}

export function logout(): Promise<void> {
  return request('/api/auth/logout/', { method: 'POST' })
}

/** The signed-in user. A 401 here just means "nobody is signed in". */
export function fetchMe(): Promise<User> {
  return request<User>('/api/auth/me/', { notifyUnauthorized: false })
}

/** Saves the user's own settings; answers the updated user. */
export function updatePreferences(preferences: Partial<Preferences>): Promise<User> {
  return request<User>('/api/auth/preferences/', { method: 'PATCH', body: preferences })
}

export function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  return request('/api/auth/password/', {
    method: 'POST',
    body: { old_password: oldPassword, new_password: newPassword },
  })
}
