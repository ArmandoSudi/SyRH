import { request } from '@/shared/utils/http'

export interface Sauvegarde {
  debut: string
  fichier: string
  taille: number
  copie: { ok: boolean; erreur: string }
}
export interface Essai {
  debut: string
  ok: boolean
  secondes?: number
  documents?: number
}
export interface EtatSauvegardes {
  /** The last that worked. */
  sauvegarde: Sauvegarde | null
  essai: Essai | null
  problemes: string[]
}

export const fetchSauvegardes = () => request<EtatSauvegardes>('/api/sauvegarde/')
