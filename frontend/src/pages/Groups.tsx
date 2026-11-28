import { useEffect, useState } from 'react'
import {
  addGroupItem,
  addGroupMember,
  assignGroupItem,
  createGroup,
  deleteGroup,
  deleteGroupItem,
  getBooks,
  getGroupDetail,
  getGroups,
  removeGroupMember,
  updateGroup,
  updateGroupItem,
  updateGroupMember,
} from '../services/api'
import type { Book, GroupBookItem, GroupDetail, GroupMember, GroupSummary, Profile, Route } from '../types'
import { StateMessage } from '../components/ui/StateMessage'

export function GroupsPage({ profile, onNavigate }: { profile: Profile; onNavigate: (path: Route) => void }) {
  const [groups, setGroups] = useState<GroupSummary[]>([])
  const [selected, setSelected] = useState<GroupDetail | null>(null)
  const [books, setBooks] = useState<Book[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  // Create group form
  const [newName, setNewName] = useState('')
  const [newDesc, setNewDesc] = useState('')

  // Rename group form (owner only)
  const [editName, setEditName] = useState('')
  const [editDesc, setEditDesc] = useState('')

  // Add member form (owner only)
  const [memberEmail, setMemberEmail] = useState('')
  const [permCreate, setPermCreate] = useState(true)
  const [permUpdate, setPermUpdate] = useState(false)
  const [permAssign, setPermAssign] = useState(false)

  // Add item form
  const [bookId, setBookId] = useState<number>(0)
  const [itemNotes, setItemNotes] = useState('')

  async function loadAll(selectId?: number) {
    setLoading(true)
    setError('')
    try {
      const [groupList, bookList] = await Promise.all([getGroups(), getBooks()])
      setGroups(groupList)
      setBooks(bookList)
      if (bookList.length > 0 && bookId === 0) setBookId(bookList[0].id)
      const targetId = selectId ?? selected?.id ?? groupList[0]?.id
      if (targetId) {
        const detail = await getGroupDetail(targetId)
        setSelected(detail)
        setEditName(detail.name)
        setEditDesc(detail.description ?? '')
      } else {
        setSelected(null)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load groups.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadAll()
  }, [])

  async function selectGroup(id: number) {
    setError('')
    setMessage('')
    try {
      const detail = await getGroupDetail(id)
      setSelected(detail)
      setEditName(detail.name)
      setEditDesc(detail.description ?? '')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load group details.')
    }
  }

  async function handleCreateGroup(e: React.FormEvent) {
    e.preventDefault()
    if (!newName.trim()) return
    setError('')
    setMessage('')
    try {
      const created = await createGroup(newName.trim(), newDesc.trim() || undefined)
      setNewName('')
      setNewDesc('')
      setMessage('Group created.')
      await loadAll(created.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create group.')
    }
  }

  async function handleRenameGroup(e: React.FormEvent) {
    e.preventDefault()
    if (!selected || !editName.trim()) return
    setError('')
    try {
      await updateGroup(selected.id, editName.trim(), editDesc.trim() || undefined)
      setMessage('Group updated.')
      await loadAll(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update group.')
    }
  }

  async function handleDeleteGroup() {
    if (!selected || !window.confirm(`Delete group "${selected.name}"?`)) return
    setError('')
    try {
      await deleteGroup(selected.id)
      setSelected(null)
      setMessage('Group deleted.')
      await loadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete group.')
    }
  }

  async function handleAddMember(e: React.FormEvent) {
    e.preventDefault()
    if (!selected || !memberEmail.trim()) return
    setError('')
    try {
      await addGroupMember(selected.id, {
        email: memberEmail.trim(),
        can_create: permCreate,
        can_update: permUpdate,
        can_assign: permAssign,
      })
      setMemberEmail('')
      setMessage('Member added.')
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to add member.')
    }
  }

  async function handleToggleMemberPerm(member: GroupMember, field: 'can_create' | 'can_update' | 'can_assign') {
    if (!selected) return
    setError('')
    try {
      await updateGroupMember(selected.id, member.user_id, {
        can_create: field === 'can_create' ? !member.can_create : member.can_create,
        can_update: field === 'can_update' ? !member.can_update : member.can_update,
        can_assign: field === 'can_assign' ? !member.can_assign : member.can_assign,
      })
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update member permissions.')
    }
  }

  async function handleRemoveMember(userId: string) {
    if (!selected) return
    setError('')
    try {
      await removeGroupMember(selected.id, userId)
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to remove member.')
    }
  }

  async function handleAddItem(e: React.FormEvent) {
    e.preventDefault()
    if (!selected || !bookId) return
    setError('')
    try {
      await addGroupItem(selected.id, { book_id: bookId, notes: itemNotes.trim() || undefined })
      setItemNotes('')
      setMessage('Book added to group.')
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to add book to group.')
    }
  }

  async function handleUpdateStatus(item: GroupBookItem, status: 'to_read' | 'reading' | 'completed') {
    if (!selected) return
    setError('')
    try {
      await updateGroupItem(selected.id, item.id, { status })
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update item.')
    }
  }

  async function handleAssign(item: GroupBookItem, assignedToId: string) {
    if (!selected) return
    setError('')
    try {
      await assignGroupItem(selected.id, item.id, assignedToId || null)
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to assign item.')
    }
  }

  async function handleDeleteItem(itemId: number) {
    if (!selected) return
    setError('')
    try {
      await deleteGroupItem(selected.id, itemId)
      await selectGroup(selected.id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete item.')
    }
  }

  if (loading) {
    return (
      <section className="form-page">
        <StateMessage loading title="Loading reading groups..." text="Just a moment." />
      </section>
    )
  }

  return (
    <section className="dashboard-page">
      <div className="dashboard-hero">
        <p className="section-kicker">COLLABORATIVE READING</p>
        <h1>Reading groups</h1>
        <p>Share book lists with teams where members hold create, update, or assign permissions.</p>
      </div>

      {error && <p className="form-error" role="alert">{error}</p>}
      {message && <p className="form-success" role="status">{message}</p>}

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 320px) 1fr', gap: '1.5rem', alignItems: 'start' }}>
        <div className="dashboard-card" style={{ textAlign: 'left', cursor: 'default' }}>
          <h2>Your groups</h2>
          {groups.length === 0 ? (
            <p>No groups yet. Create one below.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '1rem' }}>
              {groups.map((g) => (
                <button
                  key={g.id}
                  type="button"
                  className={`button ${selected?.id === g.id ? 'button-primary' : 'button-secondary'}`}
                  style={{ justifyContent: 'space-between', textAlign: 'left' }}
                  onClick={() => void selectGroup(g.id)}
                >
                  <span>{g.name}</span>
                  <small>{g.is_owner ? 'Owner' : 'Member'}</small>
                </button>
              ))}
            </div>
          )}

          <form onSubmit={handleCreateGroup} style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginTop: '1rem' }}>
            <h3>Create group</h3>
            <input
              type="text"
              placeholder="Group name"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              required
            />
            <input
              type="text"
              placeholder="Description (optional)"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
            />
            <button type="submit" className="button button-primary">Create group</button>
          </form>
        </div>

        <div className="dashboard-card" style={{ textAlign: 'left', cursor: 'default' }}>
          {!selected ? (
            <StateMessage title="Select a group" text="Choose a group from the left or create a new one." />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '1rem', flexWrap: 'wrap' }}>
                <div>
                  <h2>{selected.name}</h2>
                  <p>{selected.description || 'No description'}</p>
                  <small>
                    Owner: {selected.owner_name || selected.owner_id} • Your permissions:{' '}
                    {selected.is_owner
                      ? 'Owner (Full)'
                      : [
                          selected.my_permissions.create && 'Create',
                          selected.my_permissions.update && 'Update',
                          selected.my_permissions.assign && 'Assign',
                        ]
                          .filter(Boolean)
                          .join(', ') || 'Read-only'}
                  </small>
                </div>
                {selected.is_owner && (
                  <button type="button" className="button button-secondary" onClick={handleDeleteGroup}>
                    Delete group
                  </button>
                )}
              </div>

              {selected.is_owner && (
                <form onSubmit={handleRenameGroup} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <input type="text" value={editName} onChange={(e) => setEditName(e.target.value)} placeholder="Rename group" required />
                  <input type="text" value={editDesc} onChange={(e) => setEditDesc(e.target.value)} placeholder="Description" />
                  <button type="submit" className="button button-secondary">Save group info</button>
                </form>
              )}

              <div>
                <h3>Shared reading list ({selected.items.length})</h3>
                {selected.my_permissions.create && (
                  <form onSubmit={handleAddItem} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
                    <select value={bookId} onChange={(e) => setBookId(Number(e.target.value))}>
                      {books.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.title} — {b.author}
                        </option>
                      ))}
                    </select>
                    <input
                      type="text"
                      placeholder="Reading notes (optional)"
                      value={itemNotes}
                      onChange={(e) => setItemNotes(e.target.value)}
                    />
                    <button type="submit" className="button button-primary">Add book</button>
                  </form>
                )}

                {selected.items.length === 0 ? (
                  <p>No books added to this group yet.</p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {selected.items.map((item) => (
                      <div key={item.id} className="admin-user-row" style={{ flexWrap: 'wrap', gap: '0.75rem' }}>
                        <div>
                          <strong>{item.book_title}</strong>
                          <small style={{ display: 'block' }}>
                            {item.book_author} • Added by {item.created_by_name || item.created_by_id}
                          </small>
                          {item.notes && <small style={{ display: 'block' }}>Note: {item.notes}</small>}
                        </div>
                        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                          <select
                            value={item.status}
                            disabled={!selected.my_permissions.update}
                            onChange={(e) => void handleUpdateStatus(item, e.target.value as 'to_read' | 'reading' | 'completed')}
                          >
                            <option value="to_read">To read</option>
                            <option value="reading">Reading</option>
                            <option value="completed">Completed</option>
                          </select>

                          <select
                            value={item.assigned_to_id ?? ''}
                            disabled={!selected.my_permissions.assign}
                            onChange={(e) => void handleAssign(item, e.target.value)}
                          >
                            <option value="">Unassigned</option>
                            <option value={selected.owner_id}>{selected.owner_name || 'Owner'}</option>
                            {selected.members.map((m) => (
                              <option key={m.user_id} value={m.user_id}>
                                {m.full_name || m.email}
                              </option>
                            ))}
                          </select>

                          {(selected.is_owner || (selected.my_permissions.update && item.created_by_id === profile.auth_user_id)) && (
                            <button type="button" className="button button-secondary" onClick={() => void handleDeleteItem(item.id)}>
                              Remove
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h3>Members ({selected.members.length})</h3>
                {selected.is_owner && (
                  <form onSubmit={handleAddMember} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center', marginBottom: '1rem' }}>
                    <input
                      type="email"
                      placeholder="Member email"
                      value={memberEmail}
                      onChange={(e) => setMemberEmail(e.target.value)}
                      required
                    />
                    <label><input type="checkbox" checked={permCreate} onChange={(e) => setPermCreate(e.target.checked)} /> Create</label>
                    <label><input type="checkbox" checked={permUpdate} onChange={(e) => setPermUpdate(e.target.checked)} /> Update</label>
                    <label><input type="checkbox" checked={permAssign} onChange={(e) => setPermAssign(e.target.checked)} /> Assign</label>
                    <button type="submit" className="button button-primary">Add member</button>
                  </form>
                )}

                {selected.members.length === 0 ? (
                  <p>No additional members yet.</p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {selected.members.map((m) => (
                      <div key={m.user_id} className="admin-user-row" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
                        <div>
                          <strong>{m.full_name || m.email}</strong>
                          <small style={{ display: 'block' }}>{m.email}</small>
                        </div>
                        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
                          <label>
                            <input
                              type="checkbox"
                              checked={m.can_create}
                              disabled={!selected.is_owner}
                              onChange={() => void handleToggleMemberPerm(m, 'can_create')}
                            />{' '}
                            Create
                          </label>
                          <label>
                            <input
                              type="checkbox"
                              checked={m.can_update}
                              disabled={!selected.is_owner}
                              onChange={() => void handleToggleMemberPerm(m, 'can_update')}
                            />{' '}
                            Update
                          </label>
                          <label>
                            <input
                              type="checkbox"
                              checked={m.can_assign}
                              disabled={!selected.is_owner}
                              onChange={() => void handleToggleMemberPerm(m, 'can_assign')}
                            />{' '}
                            Assign
                          </label>
                          {selected.is_owner && (
                            <button type="button" className="button button-secondary" onClick={() => void handleRemoveMember(m.user_id)}>
                              Remove
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      <div style={{ marginTop: '1.5rem' }}>
        <button className="button button-secondary" onClick={() => onNavigate('/')}>Back to home</button>
      </div>
    </section>
  )
}
