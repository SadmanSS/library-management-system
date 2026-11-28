import { useEffect, useState } from 'react'
import {
  banUser,
  bulkBanUsers,
  bulkDeleteAdminBooks,
  bulkDeleteAdminGroups,
  bulkUnbanUsers,
  deleteAdminBook,
  deleteAdminGroup,
  downloadAdminCsv,
  getAdminRecords,
  getAdminStats,
  getAdminUserDetail,
  getAuditLogs,
  getSecuritySummary,
  getUsers,
  revokeAdminUserSessions,
  unbanUser,
  updateUserRole,
} from '../../services/api'
import type {
  AdminRecordsResponse,
  AdminStats,
  AdminUserDetail,
  AuditLogEntry,
  Profile,
  Role,
  Route,
  SecuritySummary,
} from '../../types'
import { StateMessage } from '../../components/ui/StateMessage'

type Tab = 'users' | 'moderation' | 'audit' | 'security'

export function Admin({ onNavigate }: { onNavigate: (path: Route) => void }) {
  const [tab, setTab] = useState<Tab>('users')
  const [stats, setStats] = useState<AdminStats | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  // Users state
  const [users, setUsers] = useState<Profile[]>([])
  const [usersTotal, setUsersTotal] = useState(0)
  const [userPage, setUserPage] = useState(1)
  const [userSearch, setUserSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [selectedUserIds, setSelectedUserIds] = useState<string[]>([])
  const [userDetail, setUserDetail] = useState<AdminUserDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState('')

  // Moderation state
  const [records, setRecords] = useState<AdminRecordsResponse>({ books: [], groups: [] })
  const [modSearch, setModSearch] = useState('')
  const [selectedBookIds, setSelectedBookIds] = useState<number[]>([])
  const [selectedGroupIds, setSelectedGroupIds] = useState<number[]>([])

  // Audit state
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([])
  const [auditTotal, setAuditTotal] = useState(0)
  const [auditPage, setAuditPage] = useState(1)
  const [auditEvent, setAuditEvent] = useState('all')
  const [auditSearch, setAuditSearch] = useState('')

  // Security state
  const [security, setSecurity] = useState<SecuritySummary | null>(null)

  async function loadStats() {
    try {
      setStats(await getAdminStats())
    } catch {
      // ignore
    }
  }

  async function loadUsers(page = userPage) {
    setLoading(true)
    setError('')
    try {
      const res = await getUsers({ q: userSearch, role: roleFilter, status: statusFilter, page, page_size: 15 })
      setUsers(res.items)
      setUsersTotal(res.total)
      setUserPage(res.page)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load users.')
    } finally {
      setLoading(false)
    }
  }

  async function loadModeration() {
    setError('')
    try {
      setRecords(await getAdminRecords(modSearch))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load records.')
    }
  }

  async function loadAudit(page = auditPage) {
    setError('')
    try {
      const res = await getAuditLogs({ event_type: auditEvent, q: auditSearch, page, page_size: 20 })
      setAuditLogs(res.items)
      setAuditTotal(res.total)
      setAuditPage(res.page)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load audit logs.')
    }
  }

  async function loadSecurity() {
    setError('')
    try {
      setSecurity(await getSecuritySummary())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load security summary.')
    }
  }

  useEffect(() => {
    void loadStats()
    void loadUsers(1)
  }, [])

  useEffect(() => {
    if (tab === 'moderation') void loadModeration()
    if (tab === 'audit') void loadAudit(1)
    if (tab === 'security') void loadSecurity()
  }, [tab])

  async function changeRole(user: Profile, role: Role) {
    setSaving(user.auth_user_id)
    setError('')
    setNotice('')
    try {
      const updated = await updateUserRole(user.auth_user_id, role)
      setUsers((cur) => cur.map((u) => (u.auth_user_id === updated.auth_user_id ? updated : u)))
      setNotice(`Updated role for ${updated.email} to ${updated.role}.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update this role.')
    } finally {
      setSaving('')
    }
  }

  async function handleBan(user: Profile) {
    const reason = window.prompt(`Enter ban reason for ${user.email}:`, 'Policy violation')
    if (!reason || !reason.trim()) return
    setError('')
    setNotice('')
    try {
      const updated = await banUser(user.auth_user_id, reason.trim())
      setUsers((cur) => cur.map((u) => (u.auth_user_id === updated.auth_user_id ? updated : u)))
      setNotice(`Banned ${updated.email}.`)
      void loadStats()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to ban user.')
    }
  }

  async function handleUnban(user: Profile) {
    setError('')
    setNotice('')
    try {
      const updated = await unbanUser(user.auth_user_id)
      setUsers((cur) => cur.map((u) => (u.auth_user_id === updated.auth_user_id ? updated : u)))
      setNotice(`Unbanned ${updated.email}.`)
      void loadStats()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to unban user.')
    }
  }

  async function handleRevokeSessions(user: Profile) {
    setError('')
    setNotice('')
    try {
      const res = await revokeAdminUserSessions(user.auth_user_id)
      setNotice(`Revoked ${res.revoked_count} active session(s) for ${user.email}.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to revoke sessions.')
    }
  }

  async function handleBulkBan() {
    if (selectedUserIds.length === 0) return
    const reason = window.prompt('Enter ban reason for selected users:', 'Bulk moderation action')
    if (!reason || !reason.trim()) return
    setError('')
    try {
      const res = await bulkBanUsers(selectedUserIds, reason.trim())
      setSelectedUserIds([])
      setNotice(`Banned ${res.updated} user(s).`)
      await loadUsers(userPage)
      void loadStats()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Bulk ban failed.')
    }
  }

  async function handleBulkUnban() {
    if (selectedUserIds.length === 0) return
    setError('')
    try {
      const res = await bulkUnbanUsers(selectedUserIds)
      setSelectedUserIds([])
      setNotice(`Unbanned ${res.updated} user(s).`)
      await loadUsers(userPage)
      void loadStats()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Bulk unban failed.')
    }
  }

  async function openUserDetail(authUserId: string) {
    setError('')
    try {
      setUserDetail(await getAdminUserDetail(authUserId))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load user details.')
    }
  }

  function exportUsers() {
    const qs = new URLSearchParams()
    if (userSearch) qs.set('q', userSearch)
    if (roleFilter !== 'all') qs.set('role', roleFilter)
    if (statusFilter !== 'all') qs.set('status', statusFilter)
    void downloadAdminCsv('users', qs.toString())
  }

  function exportRecords() {
    const qs = modSearch ? `q=${encodeURIComponent(modSearch)}` : ''
    void downloadAdminCsv('records', qs)
  }

  function exportActivity() {
    const qs = new URLSearchParams()
    if (auditEvent !== 'all') qs.set('event_type', auditEvent)
    if (auditSearch) qs.set('q', auditSearch)
    void downloadAdminCsv('activity', qs.toString())
  }

  return (
    <section className="dashboard-page">
      <div className="dashboard-hero admin-dashboard-hero">
        <p className="section-kicker">ADMINISTRATION</p>
        <h1>Admin control center</h1>
        <p>Manage users, enforce bans, moderate content, inspect audit logs, and export reports.</p>
      </div>

      {stats && (
        <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1.25rem' }}>
          <div className="dashboard-card" style={{ flex: '1 1 160px', cursor: 'default' }}>
            <strong>{stats.total_users}</strong> Users ({stats.banned_users} banned)
          </div>
          <div className="dashboard-card" style={{ flex: '1 1 160px', cursor: 'default' }}>
            <strong>{stats.total_books}</strong> Books / <strong>{stats.total_borrowings}</strong> Borrowings
          </div>
          <div className="dashboard-card" style={{ flex: '1 1 160px', cursor: 'default' }}>
            <strong>{stats.total_groups}</strong> Groups ({stats.new_users_7d} new users 7d)
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
        <button className={`button ${tab === 'users' ? 'button-primary' : 'button-secondary'}`} onClick={() => setTab('users')}>Users</button>
        <button className={`button ${tab === 'moderation' ? 'button-primary' : 'button-secondary'}`} onClick={() => setTab('moderation')}>Content Moderation</button>
        <button className={`button ${tab === 'audit' ? 'button-primary' : 'button-secondary'}`} onClick={() => setTab('audit')}>Audit Log</button>
        <button className={`button ${tab === 'security' ? 'button-primary' : 'button-secondary'}`} onClick={() => setTab('security')}>Security View</button>
      </div>

      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}

      {tab === 'users' && (
        <div className="dashboard-card" style={{ textAlign: 'left', cursor: 'default' }}>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem', alignItems: 'center' }}>
            <input type="text" placeholder="Search email or name..." value={userSearch} onChange={(e) => setUserSearch(e.target.value)} />
            <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
              <option value="all">All roles</option>
              <option value="member">Member</option>
              <option value="librarian">Librarian</option>
              <option value="admin">Admin</option>
            </select>
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="all">All statuses</option>
              <option value="active">Active</option>
              <option value="banned">Banned</option>
            </select>
            <button className="button button-primary" onClick={() => void loadUsers(1)}>Filter</button>
            <button className="button button-secondary" onClick={exportUsers}>Export CSV</button>
            {selectedUserIds.length > 0 && (
              <>
                <button className="button button-secondary" onClick={() => void handleBulkBan()}>Bulk Ban ({selectedUserIds.length})</button>
                <button className="button button-secondary" onClick={() => void handleBulkUnban()}>Bulk Unban ({selectedUserIds.length})</button>
              </>
            )}
          </div>

          {loading ? (
            <StateMessage loading title="Loading users..." text="Just a moment." />
          ) : (
            <div className="admin-user-list">
              {users.map((user) => (
                <div className="admin-user-row" key={user.auth_user_id} style={{ flexWrap: 'wrap', gap: '0.75rem' }}>
                  <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    <input
                      type="checkbox"
                      checked={selectedUserIds.includes(user.auth_user_id)}
                      onChange={(e) =>
                        setSelectedUserIds((cur) =>
                          e.target.checked ? [...cur, user.auth_user_id] : cur.filter((id) => id !== user.auth_user_id)
                        )
                      }
                    />
                    <div>
                      <strong>{user.full_name || user.email}</strong>
                      <small style={{ display: 'block' }}>
                        {user.email} {user.is_banned ? `• BANNED (${user.ban_reason || 'No reason'})` : ''}
                      </small>
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
                    <select
                      value={user.role}
                      disabled={saving === user.auth_user_id}
                      onChange={(e) => void changeRole(user, e.target.value as Role)}
                    >
                      <option value="member">Member</option>
                      <option value="librarian">Librarian</option>
                      <option value="admin">Admin</option>
                    </select>
                    <button className="button button-secondary" onClick={() => void openUserDetail(user.auth_user_id)}>Details</button>
                    {user.is_banned ? (
                      <button className="button button-secondary" onClick={() => void handleUnban(user)}>Unban</button>
                    ) : (
                      <button className="button button-secondary" onClick={() => void handleBan(user)}>Ban</button>
                    )}
                    <button className="button button-secondary" onClick={() => void handleRevokeSessions(user)}>Revoke sessions</button>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div style={{ display: 'flex', gap: '0.5rem', marginTop: '1rem', alignItems: 'center' }}>
            <button className="button button-secondary" disabled={userPage <= 1} onClick={() => void loadUsers(userPage - 1)}>Prev</button>
            <span>Page {userPage} ({usersTotal} total)</span>
            <button className="button button-secondary" disabled={userPage * 15 >= usersTotal} onClick={() => void loadUsers(userPage + 1)}>Next</button>
          </div>

          {userDetail && (
            <div style={{ marginTop: '1.5rem', padding: '1rem', border: '1px solid var(--border-color, #ccc)', borderRadius: '8px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <h3>User detail: {userDetail.profile.full_name || userDetail.profile.email}</h3>
                <button className="button button-secondary" onClick={() => setUserDetail(null)}>Close</button>
              </div>
              <p>Role: {userDetail.profile.role} • Status: {userDetail.profile.is_banned ? 'Banned' : 'Active'}</p>
              <p>Borrowings: {userDetail.borrowings.length} • Groups: {userDetail.groups.length} • Active sessions: {userDetail.sessions.length}</p>
              <h4>Recent Activity</h4>
              <ul>
                {userDetail.recent_activity.slice(0, 10).map((a) => (
                  <li key={a.id}>[{a.event_type}] {a.details} ({new Date(a.created_at).toLocaleString()})</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {tab === 'moderation' && (
        <div className="dashboard-card" style={{ textAlign: 'left', cursor: 'default' }}>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
            <input type="text" placeholder="Filter books or groups..." value={modSearch} onChange={(e) => setModSearch(e.target.value)} />
            <button className="button button-primary" onClick={() => void loadModeration()}>Filter</button>
            <button className="button button-secondary" onClick={exportRecords}>Export Books CSV</button>
            {selectedBookIds.length > 0 && (
              <button
                className="button button-secondary"
                onClick={async () => {
                  await bulkDeleteAdminBooks(selectedBookIds)
                  setSelectedBookIds([])
                  await loadModeration()
                  void loadStats()
                }}
              >
                Delete Selected Books ({selectedBookIds.length})
              </button>
            )}
            {selectedGroupIds.length > 0 && (
              <button
                className="button button-secondary"
                onClick={async () => {
                  await bulkDeleteAdminGroups(selectedGroupIds)
                  setSelectedGroupIds([])
                  await loadModeration()
                  void loadStats()
                }}
              >
                Delete Selected Groups ({selectedGroupIds.length})
              </button>
            )}
          </div>

          <h3>Books ({records.books.length})</h3>
          <div className="admin-user-list" style={{ marginBottom: '1.5rem' }}>
            {records.books.map((b) => (
              <div key={b.id} className="admin-user-row">
                <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <input
                    type="checkbox"
                    checked={selectedBookIds.includes(b.id)}
                    onChange={(e) =>
                      setSelectedBookIds((cur) => (e.target.checked ? [...cur, b.id] : cur.filter((id) => id !== b.id)))
                    }
                  />
                  <span><strong>{b.title}</strong> — {b.author} ({b.isbn})</span>
                </label>
                <button
                  className="button button-secondary"
                  onClick={async () => {
                    await deleteAdminBook(b.id)
                    await loadModeration()
                    void loadStats()
                  }}
                >
                  Delete
                </button>
              </div>
            ))}
          </div>

          <h3>Groups ({records.groups.length})</h3>
          <div className="admin-user-list">
            {records.groups.map((g) => (
              <div key={g.id} className="admin-user-row">
                <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                  <input
                    type="checkbox"
                    checked={selectedGroupIds.includes(g.id)}
                    onChange={(e) =>
                      setSelectedGroupIds((cur) => (e.target.checked ? [...cur, g.id] : cur.filter((id) => id !== g.id)))
                    }
                  />
                  <span><strong>{g.name}</strong> — {g.description || 'No description'}</span>
                </label>
                <button
                  className="button button-secondary"
                  onClick={async () => {
                    await deleteAdminGroup(g.id)
                    await loadModeration()
                    void loadStats()
                  }}
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'audit' && (
        <div className="dashboard-card" style={{ textAlign: 'left', cursor: 'default' }}>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
            <input type="text" placeholder="Search email, IP, details..." value={auditSearch} onChange={(e) => setAuditSearch(e.target.value)} />
            <select value={auditEvent} onChange={(e) => setAuditEvent(e.target.value)}>
              <option value="all">All events</option>
              <option value="login">Login</option>
              <option value="failed_login">Failed login</option>
              <option value="logout">Logout</option>
              <option value="password_change">Password change</option>
              <option value="role_change">Role change</option>
              <option value="ban">Ban</option>
              <option value="unban">Unban</option>
              <option value="delete">Delete</option>
              <option value="export">Export</option>
            </select>
            <button className="button button-primary" onClick={() => void loadAudit(1)}>Filter</button>
            <button className="button button-secondary" onClick={exportActivity}>Export CSV</button>
          </div>

          <div className="admin-user-list">
            {auditLogs.map((log) => (
              <div key={log.id} className="admin-user-row" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
                <div>
                  <strong>[{log.event_type}]</strong> {log.actor_email || 'Anonymous'}
                  <small style={{ display: 'block' }}>{log.details}</small>
                </div>
                <small>
                  IP: {log.ip_address || 'n/a'} • {log.browser || 'n/a'} • {new Date(log.created_at).toLocaleString()}
                </small>
              </div>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', marginTop: '1rem', alignItems: 'center' }}>
            <button className="button button-secondary" disabled={auditPage <= 1} onClick={() => void loadAudit(auditPage - 1)}>Prev</button>
            <span>Page {auditPage} ({auditTotal} events)</span>
            <button className="button button-secondary" disabled={auditPage * 20 >= auditTotal} onClick={() => void loadAudit(auditPage + 1)}>Next</button>
          </div>
        </div>
      )}

      {tab === 'security' && (
        <div className="dashboard-card" style={{ textAlign: 'left', cursor: 'default' }}>
          <h3>Failed Logins by IP</h3>
          {security?.failed_by_ip.length ? (
            <ul>
              {security.failed_by_ip.map((item) => (
                <li key={item.ip_address}>{item.ip_address}: {item.attempts} failed attempt(s)</li>
              ))}
            </ul>
          ) : (
            <p>No failed login attempts recorded by IP.</p>
          )}

          <h3>Failed Logins by Account</h3>
          {security?.failed_by_account.length ? (
            <ul>
              {security.failed_by_account.map((item) => (
                <li key={item.email}>{item.email}: {item.attempts} failed attempt(s)</li>
              ))}
            </ul>
          ) : (
            <p>No failed login attempts recorded by account.</p>
          )}
        </div>
      )}

      <div style={{ marginTop: '1.5rem' }}>
        <button className="button button-secondary" onClick={() => onNavigate('/')}>Back to home</button>
      </div>
    </section>
  )
}
