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
}

export function login(username: string, password: string): Promise<User> {
  return request<User>('/api/auth/login/', { method: 'POST', body: { username, password } })
}

export function logout(): Promise<void> {
  return request('/api/auth/logout/', { method: 'POST' })
}

/** The signed-in user. A 401 here just means "nobody is signed in". */
export function fetchMe(): Promise<User> {
  return request<User>('/api/auth/me/', { notifyUnauthorized: false })
}

export function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  return request('/api/auth/password/', {
    method: 'POST',
    body: { old_password: oldPassword, new_password: newPassword },
  })
}
