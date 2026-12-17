import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getAdminDashboardAnalytics, getAdminOrders, getAdminSupportTickets } from '../services/api'

function AdminDashboard() {
  const [data, setData] = useState(null)
  const [orders, setOrders] = useState([])
  const [supportTickets, setSupportTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadOverview() {
    try {
      const [analytics, orderData, tickets] = await Promise.all([getAdminDashboardAnalytics(), getAdminOrders(), getAdminSupportTickets()])
      setData(analytics)
      setOrders(orderData.orders || [])
      setSupportTickets(tickets)
    } catch (loadError) {
      setError(loadError.message || 'Could not load the admin overview.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { loadOverview() }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  function retryOverview() {
    setLoading(true)
    setError('')
    loadOverview()
  }

  const needsAttention = orders.filter((order) =>
    order.payment_status === 'failed' || order.payment_status === 'created' || order.status === 'payment_pending'
  ).length
  const openTickets = supportTickets.filter((ticket) => ticket.status !== 'resolved').length

  return (
    <div className="role-dashboard-page admin-workspace-page">
      <header className="role-dashboard-header">
        <div><span className="customer-eyebrow">PLATFORM WORKSPACE</span><h1>Admin overview</h1><p>Review marketplace activity and work that needs attention.</p></div>
        <Link to="/admin/analytics" className="secondary-button">View analytics →</Link>
      </header>
      {error && <div className="error-message role-dashboard-error" role="alert"><span>{error}</span><button type="button" className="clear-button" onClick={retryOverview}>Try again</button></div>}

      <section className="role-dashboard-stats admin-workspace-stats" aria-label="Platform overview">
        <article><span className="role-stat-icon">◇</span><span>Pending listings</span><strong>{loading ? '—' : data?.products.pending ?? 0}</strong><small>Waiting for product review</small></article>
        <article><span className="role-stat-icon role-stat-icon-warm">⇄</span><span>Orders</span><strong>{loading ? '—' : data?.orders.total ?? 0}</strong><small>Across the marketplace</small></article>
        <article><span className="role-stat-icon role-stat-icon-blue">♙</span><span>Active users</span><strong>{loading ? '—' : data?.users.active ?? 0}</strong><small>{data?.users.sellers ?? 0} sellers</small></article>
        <article><span className="role-stat-icon role-stat-icon-purple">₹</span><span>Recorded revenue</span><strong>{loading ? '—' : `₹${Number(data?.revenue.total ?? 0).toLocaleString('en-IN')}`}</strong><small>Order totals recorded</small></article>
      </section>

      <section className="role-dashboard-workspace">
        <div className="role-work-queue">
          <div className="role-section-title"><div><span className="customer-eyebrow">MODERATION & OPERATIONS</span><h2>Work queue</h2></div></div>
          <Link to="/admin/products" className="role-work-link"><span className="role-work-icon role-work-icon-warm">◇</span><span><strong>Review product listings</strong><small>{loading ? 'Loading review queue' : `${data?.products.pending ?? 0} pending approval`}</small></span><b>→</b></Link>
          <Link to="/admin/orders" className="role-work-link"><span className="role-work-icon">⇄</span><span><strong>Review recent orders</strong><small>{loading ? 'Loading orders' : needsAttention ? `${needsAttention} recent payment/order issue${needsAttention === 1 ? '' : 's'} to review` : 'Recent order and payment activity'}</small></span><b>→</b></Link>
          <Link to="/admin/support" className="role-work-link"><span className="role-work-icon role-work-icon-blue">✉</span><span><strong>Customer support</strong><small>{loading ? 'Loading support queue' : `${openTickets} open or in-progress request${openTickets === 1 ? '' : 's'}`}</small></span><b>→</b></Link>
          <Link to="/admin/users" className="role-work-link"><span className="role-work-icon role-work-icon-blue">♙</span><span><strong>Manage accounts</strong><small>{loading ? 'Loading user totals' : `${data?.users.inactive ?? 0} inactive account${data?.users.inactive === 1 ? '' : 's'}`}</small></span><b>→</b></Link>
        </div>
        <aside className="role-dashboard-note"><span className="role-note-spark" aria-hidden="true">✳</span><span className="customer-eyebrow">PLATFORM HEALTH</span><h2>Keep the marketplace moving</h2><p>Review pending listings, check recent payment activity, and keep seller and customer accounts up to date.</p><Link to="/admin/analytics" className="customer-text-link">Open platform analytics <span aria-hidden="true">→</span></Link></aside>
      </section>
    </div>
  )
}

export default AdminDashboard
