/**
 * The one place that talks to the API.
 *
 * Sends the CSRF token on unsafe methods, parses JSON, and turns every failure
 * into an ApiError that carries the HTTP status and DRF's per-field messages.
 */

export type FieldErrors = Record<string, string[]>

export class ApiError extends Error {
  readonly status: number
  readonly fieldErrors: FieldErrors
  /** The parsed response body, for answers richer than field errors (data import D8). */
  readonly body: unknown

  constructor(status: number, message: string, fieldErrors: FieldErrors = {}, body?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
    this.body = body
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  /** Set to false when a 401 is an expected answer, not an expired session. */
  notifyUnauthorized?: boolean
}

const CSRF_COOKIE = 'csrftoken'
const CSRF_URL = '/api/auth/csrf/'

let unauthorizedHandler: (() => void) | null = null

/** Registers what happens when the session turns out to be gone (HTTP 401). */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}

function readCookie(name: string): string | null {
  const prefix = `${name}=`
  const entry = document.cookie.split('; ').find((part) => part.startsWith(prefix))
  return entry ? decodeURIComponent(entry.slice(prefix.length)) : null
}

async function csrfToken(): Promise<string> {
  // Django only sets the cookie once asked, so the first unsafe call fetches it.
  if (!readCookie(CSRF_COOKIE)) {
    await fetch(CSRF_URL, { credentials: 'same-origin' })
  }
  return readCookie(CSRF_COOKIE) ?? ''
}

function asMessages(value: unknown): string[] {
  return (Array.isArray(value) ? value : [value]).map(String)
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value)
}

/**
 * An ApiError from a status and a parsed body (undefined when not JSON). Errors of a
 * nested section come flattened with a dotted key: {"contrat": {"date_fin": [...]}}
 * becomes fieldErrors["contrat.date_fin"].
 */
function apiErrorFrom(status: number, body: unknown): ApiError {
  let message = `API responded with HTTP ${status}`
  const fieldErrors: FieldErrors = {}
  const walk = (node: Record<string, unknown>, prefix: string) => {
    for (const [key, value] of Object.entries(node)) {
      if (!prefix && (key === 'detail' || key === 'non_field_errors')) {
        message = asMessages(value)[0] ?? message
      } else if (isRecord(value)) {
        walk(value, `${prefix}${key}.`)
      } else {
        fieldErrors[`${prefix}${key}`] = asMessages(value)
      }
    }
  }
  if (isRecord(body)) walk(body, '')
  return new ApiError(status, message, fieldErrors, body)
}

/** The messages of an error that belong to no field ("non_field_errors", "detail"), which
 * apiErrorFrom keeps out of fieldErrors; empty when the body has none. */
export function messagesHorsChamps(error: ApiError): string[] {
  const body = error.body
  if (!isRecord(body)) return []
  return [...asMessages(body.non_field_errors ?? []), ...asMessages(body.detail ?? [])]
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: unknown
  try {
    body = await response.json()
  } catch {
    // Not JSON (proxy error page, empty body): keep the generic message.
  }
  return apiErrorFrom(response.status, body)
}

export async function request<T = void>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, notifyUnauthorized = true } = options
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }
  if (method !== 'GET') {
    headers['X-CSRFToken'] = await csrfToken()
  }

  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin',
  })

  if (!response.ok) {
    if (response.status === 401 && notifyUnauthorized) {
      unauthorizedHandler?.()
    }
    throw await toApiError(response)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return response.json()
}

export interface Fichier {
  nom: string
  contenu: Blob
}

/** The name of Content-Disposition; the API gives plain ASCII names to the files it makes. */
function nomFichier(response: Response): string {
  return /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? ''
}

/**
 * Asks for a file that the server makes on demand, so that the page can show that it is being made
 * and say why it is refused, which a link cannot. A form makes it a POST.
 */
export async function fetchFichier(path: string, form?: FormData): Promise<Fichier> {
  const response = await fetch(path, {
    method: form ? 'POST' : 'GET',
    headers: form ? { 'X-CSRFToken': await csrfToken() } : {},
    body: form,
    credentials: 'same-origin',
  })
  if (!response.ok) {
    if (response.status === 401) unauthorizedHandler?.()
    throw await toApiError(response)
  }
  return { nom: nomFichier(response), contenu: await response.blob() }
}

/** Hands a file to the browser's downloads. */
export function telecharger(fichier: Fichier): void {
  const url = URL.createObjectURL(fichier.contenu)
  const lien = document.createElement('a')
  lien.href = url
  lien.download = fichier.nom
  document.body.append(lien)
  lien.click()
  lien.remove()
  // Some browsers read the address after the click.
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

/**
 * Sends a multipart form with upload progress (fetch reports none), with the same
 * CSRF token, ApiError and lost-session behaviour as request().
 * onProgress receives a fraction from 0 to 1.
 */
export async function upload<T>(
  path: string,
  form: FormData,
  onProgress?: (fraction: number) => void,
  method: 'POST' | 'PATCH' = 'POST',
): Promise<T> {
  const token = await csrfToken()
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(method, path)
    xhr.withCredentials = true
    xhr.setRequestHeader('Accept', 'application/json')
    xhr.setRequestHeader('X-CSRFToken', token)
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) onProgress(event.loaded / event.total)
    }
    xhr.onerror = () => reject(new ApiError(0, "Le serveur n'a pas pu être joint."))
    xhr.onload = () => {
      let body: unknown
      try {
        body = xhr.responseText ? JSON.parse(xhr.responseText) : undefined
      } catch {
        body = undefined
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(body as T)
        return
      }
      if (xhr.status === 401) unauthorizedHandler?.()
      reject(apiErrorFrom(xhr.status, body))
    }
    xhr.send(form)
  })
}
