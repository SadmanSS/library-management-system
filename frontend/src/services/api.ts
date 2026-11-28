import type {
  AdminRecordsResponse,
  AdminStats,
  AdminUserDetail,
  Book,
  BookInput,
  BookWithCoverInput,
  Borrowing,
  GroupBookItem,
  GroupDetail,
  GroupMember,
  GroupSummary,
  LibrarySchedule,
  PaginatedAuditLogs,
  PaginatedUsers,
  Profile,
  Role,
  SecuritySummary,
  UserSession,
} from '../types'
import { getClientDeviceInfo } from '../utils/deviceDetection'

let refreshPromise: Promise<string | null> | null = null

async function tryRefreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise
  refreshPromise = (async () => {
    try {
      const res = await fetch('/api/auth/refresh', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
      })
      if (!res.ok) return null
      const data = (await res.json()) as { access_token?: string }
      if (data.access_token && typeof window !== 'undefined') {
        window.localStorage.setItem('lms_access_token', data.access_token)
        return data.access_token
      }
      return null
    } catch {
      return null
    } finally {
      refreshPromise = null
    }
  })()
  return refreshPromise
}

async function parseResponseBody<T>(response: Response): Promise<(T & { detail?: string }) | undefined> {
  if (response.status === 204) return undefined
  const text = await response.text()
  if (!text) return undefined
  try {
    return JSON.parse(text) as T & { detail?: string }
  } catch {
    return { detail: text.slice(0, 200) } as T & { detail?: string }
  }
}

async function request<T>(path: string, init?: RequestInit, retryOn401 = true): Promise<T> {
  const isFormData = init?.body instanceof FormData
  const token = typeof window !== 'undefined' ? window.localStorage.getItem('lms_access_token') : null
  const { headers: customHeaders, ...restInit } = init ?? {}
  const deviceInfo = getClientDeviceInfo()

  const response = await fetch(`/api${path}`, {
    ...restInit,
    credentials: 'include',
    headers: {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      'X-Device-Type': deviceInfo.device_type,
      'X-Device-Browser': deviceInfo.browser,
      'X-Device-OS': deviceInfo.os,
      ...customHeaders,
    },
  })

  const skipRefreshPaths = ['/auth/login', '/auth/register', '/auth/refresh']
  if (response.status === 401 && retryOn401 && !skipRefreshPaths.includes(path)) {
    const newToken = await tryRefreshAccessToken()
    if (newToken) {
      return request<T>(path, init, false)
    }
    if (typeof window !== 'undefined') {
      window.localStorage.removeItem('lms_access_token')
      window.dispatchEvent(new CustomEvent('lms:auth-expired'))
    }
  }

  const body = await parseResponseBody<T>(response)
  if (!response.ok) {
    throw new Error(body?.detail ?? 'The request could not be completed.')
  }
  return body as T
}

export const getBooks = () => request<Book[]>('/books')
export const getBook = (id: number) => request<Book>(`/books/${id}`)
export const updateBook = (id: number, book: BookInput) =>
  request<Book>(`/books/${id}`, {
    method: 'PUT',
    body: JSON.stringify(book),
  })
export const updateBookWithCover = (id: number, book: BookInput & { cover: File }) => {
  const form = new FormData()
  Object.entries(book).forEach(([key, value]) =>
    form.append(key, value instanceof File ? value : String(value ?? ''))
  )
  return request<Book>(`/books/${id}/with-cover`, { method: 'PUT', body: form })
}
export const deleteBook = (id: number) => request<void>(`/books/${id}`, { method: 'DELETE' })

export const createBook = (book: BookInput) =>
  request<Book>('/books', {
    method: 'POST',
    body: JSON.stringify(book),
  })

export const createBookWithCover = (book: BookWithCoverInput) => {
  const form = new FormData()
  Object.entries(book).forEach(([key, value]) => form.append(key, value instanceof File ? value : String(value)))
  return request<Book>('/books/with-cover', { method: 'POST', body: form })
}

export const getBorrowing = (id: number) => request<Borrowing>(`/borrowings/${id}`)
export const getBorrowings = () => request<Borrowing[]>('/borrowings')

export const createBorrowing = (
  input: Pick<Borrowing, 'book_id' | 'borrower_name' | 'borrower_contact' | 'due_date'>
) => request<Borrowing>('/borrowings', { method: 'POST', body: JSON.stringify(input) })

export const returnBorrowing = (id: number) => request<Borrowing>(`/borrowings/${id}/return`, { method: 'POST' })

export const hasAuthToken = () =>
  typeof window !== 'undefined' && Boolean(window.localStorage.getItem('lms_access_token'))
export const refreshSession = tryRefreshAccessToken
export const getCurrentProfile = () => request<Profile>('/auth/me')
export const login = (email: string, password: string) =>
  request<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
export const register = (email: string, password: string, full_name: string, phone: string) =>
  request<{ access_token?: string; message: string }>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ email, password, full_name, phone }),
  })
export const logout = (scope: 'local' | 'others' | 'global' = 'local') =>
  request<{ message: string; scope: string }>(`/auth/logout?scope=${scope}`, { method: 'POST' })
export const changePassword = (current_password: string, new_password: string) =>
  request<{ message: string }>('/auth/change-password', {
    method: 'POST',
    body: JSON.stringify({ current_password, new_password }),
  })
export const getUserSessions = () => request<UserSession[]>('/auth/me/sessions')
export const revokeUserSession = (sessionId: string) =>
  request<{ message: string }>(`/auth/me/sessions/${encodeURIComponent(sessionId)}`, { method: 'DELETE' })
export const requestPasswordReset = (email: string, redirectTo?: string) =>
  request<{ message: string }>('/auth/password-reset', {
    method: 'POST',
    body: JSON.stringify({ email, redirect_to: redirectTo }),
  })
export const updateProfile = (full_name: string, phone?: string, avatar_url?: string | null) =>
  request<Profile>('/auth/me', {
    method: 'PUT',
    body: JSON.stringify({
      full_name,
      ...(phone !== undefined ? { phone } : {}),
      ...(avatar_url !== undefined ? { avatar_url } : {}),
    }),
  })

export const uploadAvatar = async (file: File) => {
  const form = new FormData()
  form.append('avatar', file)
  return request<Profile>('/auth/me/avatar', {
    method: 'POST',
    body: form,
  })
}
export const deleteAvatar = () => request<Profile>('/auth/me/avatar', { method: 'DELETE' })

// Groups API
export const getGroups = () => request<GroupSummary[]>('/groups')
export const createGroup = (name: string, description?: string) =>
  request<GroupDetail>('/groups', { method: 'POST', body: JSON.stringify({ name, description }) })
export const getGroupDetail = (groupId: number) => request<GroupDetail>(`/groups/${groupId}`)
export const updateGroup = (groupId: number, name: string, description?: string) =>
  request<GroupSummary>(`/groups/${groupId}`, { method: 'PATCH', body: JSON.stringify({ name, description }) })
export const deleteGroup = (groupId: number) => request<void>(`/groups/${groupId}`, { method: 'DELETE' })
export const addGroupMember = (
  groupId: number,
  payload: { email: string; can_create: boolean; can_update: boolean; can_assign: boolean }
) => request<GroupMember>(`/groups/${groupId}/members`, { method: 'POST', body: JSON.stringify(payload) })
export const updateGroupMember = (
  groupId: number,
  userId: string,
  payload: { can_create: boolean; can_update: boolean; can_assign: boolean }
) =>
  request<GroupMember>(`/groups/${groupId}/members/${encodeURIComponent(userId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
export const removeGroupMember = (groupId: number, userId: string) =>
  request<void>(`/groups/${groupId}/members/${encodeURIComponent(userId)}`, { method: 'DELETE' })
export const addGroupItem = (
  groupId: number,
  payload: { book_id: number; notes?: string; status?: 'to_read' | 'reading' | 'completed'; assigned_to_id?: string | null }
) => request<GroupBookItem>(`/groups/${groupId}/items`, { method: 'POST', body: JSON.stringify(payload) })
export const updateGroupItem = (
  groupId: number,
  itemId: number,
  payload: { notes?: string; status?: 'to_read' | 'reading' | 'completed' }
) => request<GroupBookItem>(`/groups/${groupId}/items/${itemId}`, { method: 'PATCH', body: JSON.stringify(payload) })
export const assignGroupItem = (groupId: number, itemId: number, assigned_to_id: string | null) =>
  request<GroupBookItem>(`/groups/${groupId}/items/${itemId}/assign`, {
    method: 'PATCH',
    body: JSON.stringify({ assigned_to_id }),
  })
export const deleteGroupItem = (groupId: number, itemId: number) =>
  request<void>(`/groups/${groupId}/items/${itemId}`, { method: 'DELETE' })

// Admin API
export const getAdminStats = () => request<AdminStats>('/admin/stats')
export const getUsers = (params?: { q?: string; role?: string; status?: string; page?: number; page_size?: number }) => {
  const qs = new URLSearchParams()
  if (params?.q) qs.set('q', params.q)
  if (params?.role && params.role !== 'all') qs.set('role', params.role)
  if (params?.status && params.status !== 'all') qs.set('status', params.status)
  if (params?.page) qs.set('page', String(params.page))
  if (params?.page_size) qs.set('page_size', String(params.page_size))
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return request<PaginatedUsers>(`/admin/users${suffix}`)
}
export const getAdminUserDetail = (authUserId: string) =>
  request<AdminUserDetail>(`/admin/users/${encodeURIComponent(authUserId)}`)
export const updateUserRole = (authUserId: string, role: Role) =>
  request<Profile>(`/admin/users/${encodeURIComponent(authUserId)}/role`, {
    method: 'PATCH',
    body: JSON.stringify({ role }),
  })
export const banUser = (authUserId: string, reason: string) =>
  request<Profile>(`/admin/users/${encodeURIComponent(authUserId)}/ban`, {
    method: 'POST',
    body: JSON.stringify({ reason }),
  })
export const unbanUser = (authUserId: string) =>
  request<Profile>(`/admin/users/${encodeURIComponent(authUserId)}/unban`, { method: 'POST' })
export const revokeAdminUserSessions = (authUserId: string) =>
  request<{ revoked_count: number }>(`/admin/users/${encodeURIComponent(authUserId)}/revoke-sessions`, {
    method: 'POST',
  })
export const bulkBanUsers = (user_ids: string[], reason: string) =>
  request<{ updated: number }>('/admin/users/bulk-ban', {
    method: 'POST',
    body: JSON.stringify({ user_ids, reason }),
  })
export const bulkUnbanUsers = (user_ids: string[]) =>
  request<{ updated: number }>('/admin/users/bulk-unban', {
    method: 'POST',
    body: JSON.stringify({ user_ids }),
  })
export const getAdminRecords = (q?: string) =>
  request<AdminRecordsResponse>(`/admin/records${q ? `?q=${encodeURIComponent(q)}` : ''}`)
export const deleteAdminBook = (bookId: number) => request<void>(`/admin/books/${bookId}`, { method: 'DELETE' })
export const bulkDeleteAdminBooks = (ids: number[]) =>
  request<{ deleted: number }>('/admin/books/bulk-delete', { method: 'POST', body: JSON.stringify({ ids }) })
export const deleteAdminGroup = (groupId: number) => request<void>(`/admin/groups/${groupId}`, { method: 'DELETE' })
export const bulkDeleteAdminGroups = (ids: number[]) =>
  request<{ deleted: number }>('/admin/groups/bulk-delete', { method: 'POST', body: JSON.stringify({ ids }) })
export const getAuditLogs = (params?: { event_type?: string; q?: string; page?: number; page_size?: number }) => {
  const qs = new URLSearchParams()
  if (params?.event_type && params.event_type !== 'all') qs.set('event_type', params.event_type)
  if (params?.q) qs.set('q', params.q)
  if (params?.page) qs.set('page', String(params.page))
  if (params?.page_size) qs.set('page_size', String(params.page_size))
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return request<PaginatedAuditLogs>(`/admin/audit-logs${suffix}`)
}
export const getSecuritySummary = () => request<SecuritySummary>('/admin/security')
export const downloadAdminCsv = async (kind: 'users' | 'records' | 'activity', queryString = '') => {
  const token = typeof window !== 'undefined' ? window.localStorage.getItem('lms_access_token') : null
  const res = await fetch(`/api/admin/export/${kind}${queryString ? `?${queryString}` : ''}`, {
    credentials: 'include',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error('Unable to export CSV.')
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${kind}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

export const getSchedule = () => request<LibrarySchedule>('/schedule')
export const updateSchedule = (schedule: LibrarySchedule) =>
  request<LibrarySchedule>('/schedule', {
    method: 'PUT',
    body: JSON.stringify(schedule),
  })
