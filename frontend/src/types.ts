export type Route = '/' | '/home' | '/categories' | '/books' | '/books/detail' | '/books/add' | '/books/edit' | '/profile' | '/borrow' | '/return' | '/groups'
  | '/login' | '/register' | '/forgot-password' | '/reset-password' | '/staff' | '/admin' | '/admin/users'

export type Role = 'member' | 'librarian' | 'admin'

export type Profile = {
  auth_user_id: string
  email: string
  full_name: string | null
  phone?: string | null
  avatar_url?: string | null
  role: Role
  is_banned?: boolean
  ban_reason?: string | null
  banned_at?: string | null
  created_at?: string | null
}

export type UserSession = {
  id: string
  device_name: string
  device_type?: string
  browser: string
  os: string
  ip_address: string | null
  last_active: string
  is_current: boolean
}

export type Book = {
  id: number
  title: string
  author: string
  isbn: string
  category: string
  description: string | null
  cover_image_url?: string | null
  total_copies: number
  available_copies: number
  created_at: string
  updated_at: string
}

export type Borrowing = {
  id: number
  book_id: number
  user_id?: string | null
  borrower_name: string
  borrower_contact: string
  borrowed_at: string
  due_date: string
  return_date: string | null
  status: string
}

export type BookInput = {
  title: string
  author: string
  isbn: string
  category: string
  description: string | null
  total_copies: number
  available_copies?: number
}

export type BookWithCoverInput = BookInput & { cover: File }

export type ScheduleException = {
  id: string
  date: string
  note: string
  is_closed: boolean
  open_time?: string
  close_time?: string
}

export type LibrarySchedule = {
  regular_open: string
  regular_close: string
  weekly_off_days: string[]
  saturday_hours?: string
  exceptions: ScheduleException[]
  last_updated_by?: string
  last_updated_at?: string
}

export type GroupMember = {
  id: number
  user_id: string
  email: string
  full_name: string | null
  can_create: boolean
  can_update: boolean
  can_assign: boolean
  joined_at: string
}

export type GroupBookItem = {
  id: number
  group_id: number
  book_id: number
  book_title: string
  book_author: string
  notes: string | null
  status: 'to_read' | 'reading' | 'completed'
  created_by_id: string
  created_by_name: string | null
  assigned_to_id: string | null
  assigned_to_name: string | null
  created_at: string
  updated_at: string
}

export type GroupSummary = {
  id: number
  name: string
  description: string | null
  owner_id: string
  owner_name: string | null
  member_count: number
  item_count: number
  is_owner: boolean
  my_permissions: {
    create: boolean
    update: boolean
    assign: boolean
  }
  created_at: string
}

export type GroupDetail = GroupSummary & {
  members: GroupMember[]
  items: GroupBookItem[]
}

export type AdminStats = {
  total_users: number
  banned_users: number
  total_books: number
  total_borrowings: number
  total_groups: number
  new_users_7d: number
  new_books_7d: number
  new_groups_7d: number
}

export type PaginatedUsers = {
  items: Profile[]
  total: number
  page: number
  page_size: number
}

export type AuditLogEntry = {
  id: number
  event_type: string
  actor_id: string | null
  actor_email: string | null
  target_type: string | null
  target_id: string | null
  ip_address: string | null
  browser: string | null
  details: string | null
  created_at: string
}

export type AdminUserDetail = {
  profile: Profile
  borrowings: Array<{
    id: number
    book_id: number
    borrower_name: string
    due_date: string
    status: string
    borrowed_at: string
  }>
  groups: Array<{ id: number; name: string; is_owner: boolean }>
  sessions: Array<{ id: string; device_name: string; ip_address: string | null; last_active: string }>
  recent_activity: AuditLogEntry[]
}

export type AdminRecordsResponse = {
  books: Array<{
    id: number
    title: string
    author: string
    isbn: string
    category: string
    available_copies: number
    total_copies: number
  }>
  groups: Array<{
    id: number
    name: string
    description: string | null
    owner_id: string
    created_at: string
  }>
}

export type PaginatedAuditLogs = {
  items: AuditLogEntry[]
  total: number
  page: number
  page_size: number
}

export type SecuritySummary = {
  failed_by_ip: Array<{ ip_address: string; attempts: number }>
  failed_by_account: Array<{ email: string; attempts: number }>
}
