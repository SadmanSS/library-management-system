import { useEffect, useState } from 'react'
import { getAdminStats } from '../../services/api'
import type { AdminStats, Route } from '../../types'

export function AdminHome({ onNavigate }: { onNavigate: (path: Route) => void }) {
  const [stats, setStats] = useState<AdminStats | null>(null)

  useEffect(() => {
    getAdminStats().then(setStats).catch(() => {})
  }, [])

  return (
    <section className="dashboard-page">
      <div className="dashboard-hero admin-dashboard-hero">
        <p className="section-kicker">SYSTEM ADMINISTRATION</p>
        <h1>Admin dashboard</h1>
        <p>Oversee users, account roles, content moderation, audit logs, and security.</p>
      </div>

      {stats && (
        <div className="dashboard-grid" style={{ marginBottom: '1.5rem' }}>
          <div className="dashboard-card" style={{ cursor: 'default' }}>
            <span>USERS</span>
            <h2>{stats.total_users}</h2>
            <p>{stats.banned_users} banned • {stats.new_users_7d} new in last 7 days</p>
          </div>
          <div className="dashboard-card" style={{ cursor: 'default' }}>
            <span>RECORDS</span>
            <h2>{stats.total_books} books</h2>
            <p>{stats.total_borrowings} borrowings • {stats.new_books_7d} new books (7d)</p>
          </div>
          <div className="dashboard-card" style={{ cursor: 'default' }}>
            <span>GROUPS</span>
            <h2>{stats.total_groups}</h2>
            <p>{stats.new_groups_7d} new reading groups in last 7 days</p>
          </div>
        </div>
      )}

      <div className="dashboard-grid">
        <button className="dashboard-card" onClick={() => onNavigate('/admin/users')}>
          <span>01</span>
          <h2>Admin control center</h2>
          <p>Manage users, bans, moderation, audit logs, security alerts, and CSV exports.</p>
        </button>
        <button className="dashboard-card" onClick={() => onNavigate('/books')}>
          <span>02</span>
          <h2>Manage catalogue</h2>
          <p>Review, edit, and maintain every book in the library collection.</p>
        </button>
        <button className="dashboard-card" onClick={() => onNavigate('/books/add')}>
          <span>03</span>
          <h2>Add new book</h2>
          <p>Register new acquisitions with cover art, category, and inventory count.</p>
        </button>
        <button className="dashboard-card" onClick={() => onNavigate('/return')}>
          <span>04</span>
          <h2>Process returns</h2>
          <p>Check in returned books from patrons, track overdue loans, and inspect borrower records.</p>
        </button>
      </div>
    </section>
  )
}
