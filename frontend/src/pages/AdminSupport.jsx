import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getAdminSupportTickets, updateAdminSupportTicket } from '../services/api'

function AdminSupport() {
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [savingId, setSavingId] = useState(null)
  const [error, setError] = useState('')

  async function loadTickets() {
    try { setTickets(await getAdminSupportTickets()) }
    catch (loadError) { setError(loadError.message || 'Could not load support requests.') }
    finally { setLoading(false) }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { loadTickets() }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  function refreshTickets() {
    setLoading(true)
    setError('')
    loadTickets()
  }

  async function updateStatus(ticketId, status) {
    setSavingId(ticketId)
    setError('')
    try {
      const updated = await updateAdminSupportTicket(ticketId, status)
      setTickets((current) => current.map((ticket) => ticket.id === ticketId ? updated : ticket))
    } catch (saveError) {
      setError(saveError.message || 'Could not update this request.')
    } finally { setSavingId(null) }
  }

  return (
    <div className="admin-orders-page">
      <div className="seller-page-header"><div><span className="customer-eyebrow">CUSTOMER CARE</span><h1>Support queue</h1><p>Review customer requests and keep their status up to date.</p></div><button type="button" className="secondary-button" onClick={refreshTickets} disabled={loading}>Refresh</button></div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {loading ? <p>Loading support requests…</p> : tickets.length === 0 ? <div className="seller-empty"><h2>All clear</h2><p>No support requests have been submitted.</p></div> : (
        <div className="support-ticket-list admin-support-list">
          {tickets.map((ticket) => <article className="support-ticket-card admin-support-card" key={ticket.id}>
            <div className="support-ticket-heading"><div><span className="customer-eyebrow">REQUEST #{ticket.id}</span><h2>{ticket.subject}</h2></div><span className={`support-status support-status-${ticket.status}`}>{ticket.status.replaceAll('_', ' ')}</span></div>
            <p className="admin-support-customer">{ticket.customer_name} · {ticket.customer_email}</p>
            <p className="admin-support-message">{ticket.message}</p>
            <footer className="admin-support-footer"><small>{new Date(ticket.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</small><label>Update status <select value={ticket.status} disabled={savingId === ticket.id} onChange={(event) => updateStatus(ticket.id, event.target.value)}><option value="open">Open</option><option value="in_progress">In progress</option><option value="resolved">Resolved</option></select></label></footer>
          </article>)}
        </div>
      )}
      <Link to="/admin-dashboard" className="catalog-back-link admin-orders-back">← Back to admin overview</Link>
    </div>
  )
}

export default AdminSupport
