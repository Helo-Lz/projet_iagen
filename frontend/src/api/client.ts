import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || ''

export const api = axios.create({
  baseURL: `${API_BASE}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Types
export interface UserProfile {
  id: number
  name: string
  age: number
  weight_kg: number
  level: 'beginner' | 'intermediate' | 'advanced' | 'expert'
  goal: string
  target_date: string
  availability_days: string
  injuries: string | null
  location_city: string
  created_at: string
  updated_at: string
}

export interface TrainingProgram {
  id: number
  user_id: number
  name: string
  description: string
  goal: string
  target_date: string
  status: 'active' | 'completed' | 'paused'
  sessions: TrainingSession[]
  created_at: string
  updated_at: string
}

export interface TrainingSession {
  id: number
  program_id: number
  date: string
  session_type: 'easy_run' | 'tempo' | 'interval' | 'long_run' | 'recovery' | 'rest'
  distance_km: number
  duration_min: number | null
  target_pace: string
  description: string
  status: 'planned' | 'completed' | 'skipped'
  order_index: number
  feedback?: SessionFeedback
}

export interface SessionFeedback {
  id: number
  session_id: number
  actual_duration_min: number | null
  actual_pace: string | null
  feeling: number
  comment: string | null
  ai_recommendation: string | null
  program_adjusted: boolean
  created_at: string
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

// API functions
export const profileApi = {
  create: (data: Omit<UserProfile, 'id' | 'created_at' | 'updated_at'>) =>
    api.post<UserProfile>('/profile', data),
  get: (id: number) => api.get<UserProfile>(`/profile/${id}`),
  list: () => api.get<UserProfile[]>('/profiles'),
  update: (id: number, data: Partial<UserProfile>) =>
    api.put<UserProfile>(`/profile/${id}`, data),
}

export const programApi = {
  generate: (userId: number, data: {
    level: string
    goal: string
    target_date: string
    availability_days: string[]
    injuries?: string
  }) => api.post<TrainingProgram>(`/program/generate/${userId}`, data),
  getActive: (userId: number) => api.get<TrainingProgram>(`/program/active/${userId}`),
  get: (id: number) => api.get<TrainingProgram>(`/program/${id}`),
  list: (userId: number) => api.get<TrainingProgram[]>(`/programs/${userId}`),
  deleteActive: (userId: number) => api.delete(`/program/active/${userId}`),
}

export const sessionApi = {
  list: (programId: number) => api.get<TrainingSession[]>(`/sessions/${programId}`),
  get: (id: number) => api.get<TrainingSession>(`/session/${id}`),
  update: (id: number, data: Partial<TrainingSession>) =>
    api.put<TrainingSession>(`/session/${id}`, data),
  submitFeedback: (sessionId: number, data: {
    actual_duration_min?: number
    actual_pace?: string
    feeling: number
    comment?: string
  }) => api.post<SessionFeedback>(`/session/${sessionId}/feedback`, data),
  listAll: (userId: number) => api.get<TrainingSession[]>(`/sessions/all/${userId}`),
}

export const chatApi = {
  getHistory: (userId: number) => api.get<ChatMessage[]>(`/chat/history/${userId}`),
  deleteHistory: (userId: number) => api.delete(`/chat/history/${userId}`),
}

export const audioApi = {
  tts: async (text: string): Promise<Blob> => {
    const response = await api.post('/tts', { text }, { responseType: 'blob' })
    return response.data
  },
  stt: async (audioBlob: Blob): Promise<string> => {
    const formData = new FormData()
    formData.append('file', audioBlob, 'recording.wav')
    const response = await api.post<{ text: string }>('/stt', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data.text
  },
}

// WebSocket helper — auto-detect ws:// vs wss:// for HTTPS (Cloudflare tunnel)
export const createChatSocket = (userId: number): WebSocket => {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const wsBase = import.meta.env.VITE_WS_URL || `${protocol}//${window.location.host}`
  return new WebSocket(`${wsBase}/api/chat/${userId}`)
}
