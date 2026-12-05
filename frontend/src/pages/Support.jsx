import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { createSupportTicket, getMySupportTickets } from '../services/api'

function Support() {
  const [tickets, setTickets] = useState([])
  const [subject, setSubject] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  async function loadTickets() {
    try { setTickets(await getMySupportTickets()) }
    catch (loadError) { setError(loadError.message || 'Could not load your support requests.') }
    finally { setLoading(false) }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { loadTickets() }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  async function submitRequest(event) {
    event.preventDefault()
    setSending(true)
    setError('')
    setSuccess('')
    try {
      await createSupportTicket({ subject: subject.trim(), message: message.trim() })
      setSubject('')
      setMessage('')
      setSuccess('Your request has been sent. You can follow its status below.')
      await loadTickets()
    } catch (submitError) {
      setError(submitError.message || 'Could not send your request.')
    } finally { setSending(false) }
  }

  return (
    <div className="support-page">
      <div className="seller-page-header"><div><span className="customer-eyebrow">SHOPSPHERE HELP</span><h1>How can we help?</h1><p>Send a message to the ShopSphere team and track your request here.</p></div><Link to="/" className="secondary-button">Back to shop</Link></div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {success && <p className="success-message" role="status">{success}</p>}
      <div className="support-layout">
        <form className="support-form" onSubmit={submitRequest}>
          <h2>Contact support</h2>
          <p>Include the order number if your question is about a purchase.</p>
          <label>Subject<input value={subject} onChange={(event) => setSubject(event.target.value)} minLength="3" maxLength="150" required placeholder="What do you need help with?" /></label>
          <label>Message<textarea value={message} onChange={(event) => setMessage(event.target.value)} minLength="10" maxLength="3000" required rows="6" placeholder="Share a few details so we can help…" /></label>
          <button className="primary-button" type="submit" disabled={sending}>{sending ? 'Sending…' : 'Send request'}</button>
        </form>
        <section className="support-ticket-section">
          <div className="role-section-title"><div><span className="customer-eyebrow">YOUR MESSAGES</span><h2>Support requests</h2></div></div>
          {loading ? <p>Loading your requests…</p> : tickets.length === 0 ? <div className="account-address-empty"><p>You haven’t sent a support request yet.</p></div> : (
            <div className="support-ticket-list">
              {tickets.map((ticket) => <article className="support-ticket-card" key={ticket.id}>
                <div className="support-ticket-heading"><strong>{ticket.subject}</strong><span className={`support-status support-status-${ticket.status}`}>{ticket.status.replaceAll('_', ' ')}</span></div>
                <p>{ticket.message}</p>
                <small>Request #{ticket.id} · {new Date(ticket.created_at).toLocaleDateString('en-IN', { dateStyle: 'medium' })}</small>
              </article>)}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

export default Support
