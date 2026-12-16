export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api').replace(/\/+$/, '')

const TOKEN_STORAGE_KEY = 'unespvoice_auth_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }
}

export class ApiError extends Error {
  status: number
  data: unknown

  constructor(message: string, status: number, data: unknown) {
    super(message)
    this.status = status
    this.data = data
  }
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`
  const headers = new Headers(options.headers || {})

  const token = getStoredToken()
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Token ${token}`)
  }

  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData
  if (!isFormData && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(url, { ...options, headers })
  const contentType = response.headers.get('content-type') || ''

  if (!response.ok) {
    let errorData: unknown = null
    let message = `HTTP ${response.status}`
    if (contentType.includes('application/json')) {
      errorData = await response.json().catch(() => null)
      if (errorData && typeof errorData === 'object') {
        const obj = errorData as Record<string, unknown>
        message = String(obj.detail || JSON.stringify(obj))
      }
    } else {
      message = (await response.text().catch(() => '')) || message
    }
    throw new ApiError(message, response.status, errorData)
  }

  if (response.status === 204) {
    return undefined as T
  }

  if (contentType.includes('application/json')) {
    return (await response.json()) as T
  }
  return (await response.text()) as unknown as T
}

export function buildApiUrl(path: string): string {
  return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`
}

export interface OrgItem {
  id: number
  name: string
  email: string
  website: string
  description: string
  member_count: number
  project_count: number
  created_at: string
}

export interface OrganizationSolicitationItem {
  id: number
  user: number
  user_name: string
  user_email: string
  org: number
  org_name: string
  message: string
  status: 'pending' | 'approved' | 'rejected'
  created_at: string
  reviewed_at: string | null
}

export interface TimelineItem {
  id?: number
  imagined_speech_file?: number
  timeline_name: string
  track_type: 'aligned' | 'audio' | 'eeg'
  label: string
  audio_label: string
  eeg_label: string
  modality: 'imagined' | 'spoken'
  start_time: string
  end_time: string
  order: number
}

export interface ImaginedSpeechFileItem {
  id: number
  file_code: string
  name: string
  creation_date: string
  total_size: string
  total_size_bytes: number
  archive_size_bytes: number
  path: string
  eeg_filename: string
  eeg_format: string
  eeg_device: string
  audio_filename: string
  audio_format: string
  compression: string
  sha256: string
  metadata_xml: string
  is_public: boolean
  project: number | null
  project_title: string | null
  user: number | null
  user_name: string | null
  org: number | null
  org_name: string | null
  timelines: TimelineItem[]
  download_url: string
  created_at: string
  updated_at: string
}

export interface ResearchProjectItem {
  id: number
  title: string
  resume: string
  article: string
  authors: string
  status: 'active' | 'inactive'
  attachment: string | null
  org: number | null
  org_name: string | null
  user: number | null
  user_name: string | null
  files_count: number
  imagined_speech_files: ImaginedSpeechFileItem[]
  created_at: string
  updated_at: string
}

export interface DashboardStatsResponse {
  total_projects: number
  active_projects: number
  my_projects: number
  total_imagined_speech_files: number
  my_imagined_speech_files: number
  total_organizations: number
  total_users: number
  total_timelines: number
  total_raw_bytes: number
  total_archive_bytes: number
  compression_ratio: number
  eeg_format_breakdown: Record<string, number>
  recent_events: Array<{
    id: number
    topic: string
    event_type: string
    entity: string
    entity_id: string
    status: string
    created_at: string
  }>
}
