import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import LogoutButton from '../components/LogoutButton'
import { getCart, getMyOrders } from '../services/api'

function readSavedUser() {
  try {
    return JSON.parse(localStorage.getItem('user') || 'null')
  } catch {
    return null
  }
}

function CustomerDashboard() {
  const user = readSavedUser()
  const [summary, setSummary] = useState({ cartCount: 0, orders: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    async function loadDashboard() {
      try {
        const [cart, orderData] = await Promise.all([getCart(), getMyOrders()])
        if (active) {
          setSummary({
            cartCount: cart.items?.reduce((count, item) => count + item.quantity, 0) ?? 0,
            orders: orderData.orders ?? [],
          })
        }
      } catch (loadError) {
        if (active) setError(loadError.message || 'Could not load your account activity.')
      } finally {
        if (active) setLoading(false)
      }
    }

    loadDashboard()
    return () => { active = false }
  }, [])

  const recentOrder = summary.orders[0]
  const firstName = user?.name?.trim().split(/\s+/)[0] || 'there'

  return (
    <section className="customer-dashboard">
      <header className="customer-dashboard-topbar">
        <div>
          <span className="customer-eyebrow">YOUR SHOPSPHERE</span>
          <h1>Your dashboard</h1>
        </div>
        <LogoutButton />
      </header>

      <section className="customer-welcome" aria-labelledby="customer-welcome-title">
        <div className="customer-welcome-copy">
          <span className="customer-welcome-kicker">A little space, just for you</span>
          <h2 id="customer-welcome-title">Welcome back, {firstName}.</h2>
          <p>Pick up where you left off, keep an eye on your orders, or find something you’ll love.</p>
          <Link to="/products" className="customer-shop-button">Explore the collection <span aria-hidden="true">↗</span></Link>
        </div>
        <div className="customer-welcome-art" aria-hidden="true">
          <span className="customer-art-sun" />
          <span className="customer-art-bag">S</span>
          <span className="customer-art-spark customer-art-spark-one">✳</span>
          <span className="customer-art-spark customer-art-spark-two">✦</span>
        </div>
      </section>

      {error && <p className="customer-dashboard-error" role="alert">{error}</p>}

      <section className="customer-overview" aria-label="Account overview">
        <article className="customer-stat-card">
          <span className="customer-stat-icon" aria-hidden="true">↗</span>
          <div><span className="customer-stat-label">Orders placed</span><strong>{loading ? '—' : summary.orders.length}</strong></div>
          <span className="customer-stat-note">Your shopping history</span>
        </article>
        <article className="customer-stat-card">
          <span className="customer-stat-icon customer-stat-icon-warm" aria-hidden="true">▱</span>
          <div><span className="customer-stat-label">Items in your cart</span><strong>{loading ? '—' : summary.cartCount}</strong></div>
          <span className="customer-stat-note">Ready when you are</span>
        </article>
        <article className="customer-stat-card customer-recent-stat">
          <span className="customer-stat-icon customer-stat-icon-blue" aria-hidden="true">✦</span>
          <div><span className="customer-stat-label">Latest order</span><strong>{loading ? '—' : recentOrder ? `#${recentOrder.order_id}` : '—'}</strong></div>
          <span className="customer-stat-note">{loading ? 'Checking your activity' : recentOrder ? `${recentOrder.items?.length ?? 0} item${recentOrder.items?.length === 1 ? '' : 's'} · ${recentOrder.status.replaceAll('_', ' ')}` : 'Your next favorite is out there'}</span>
        </article>
      </section>

      <section className="customer-dashboard-lower">
        <div className="customer-shortcuts-section">
          <div className="customer-section-heading">
            <div><span className="customer-eyebrow">MAKE YOURSELF AT HOME</span><h2>Quick links</h2></div>
          </div>
          <div className="customer-shortcuts">
            <Link to="/orders" className="customer-shortcut-card">
              <span className="customer-shortcut-icon" aria-hidden="true">▤</span>
              <span><strong>My orders</strong><small>Track deliveries and revisit past purchases.</small></span>
              <span className="customer-shortcut-arrow" aria-hidden="true">↗</span>
            </Link>
            <Link to="/cart" className="customer-shortcut-card">
              <span className="customer-shortcut-icon customer-shortcut-icon-peach" aria-hidden="true">▱</span>
              <span><strong>Your cart</strong><small>Your saved picks are waiting for you.</small></span>
              <span className="customer-shortcut-arrow" aria-hidden="true">↗</span>
            </Link>
            <Link to="/products" className="customer-shortcut-card">
              <span className="customer-shortcut-icon customer-shortcut-icon-blue" aria-hidden="true">✳</span>
              <span><strong>Discover more</strong><small>Browse the latest from our sellers.</small></span>
              <span className="customer-shortcut-arrow" aria-hidden="true">↗</span>
            </Link>
          </div>
        </div>

        <aside className="customer-recent-order">
          <div className="customer-section-heading">
            <div><span className="customer-eyebrow">AT A GLANCE</span><h2>Recent order</h2></div>
          </div>
          {loading ? (
            <p className="customer-recent-empty">Loading your latest order…</p>
          ) : recentOrder ? (
            <div className="customer-recent-order-content">
              <div className="customer-order-icon" aria-hidden="true">✦</div>
              <div className="customer-order-summary">
                <strong>Order #{recentOrder.order_id}</strong>
                <span>{recentOrder.items?.length ?? 0} item{recentOrder.items?.length === 1 ? '' : 's'} · ₹{Number(recentOrder.total_amount).toLocaleString('en-IN')}</span>
              </div>
              <span className={`customer-order-status customer-order-status-${recentOrder.status}`}>{recentOrder.status.replaceAll('_', ' ')}</span>
              <Link to="/orders" className="customer-view-orders">View all orders <span aria-hidden="true">→</span></Link>
            </div>
          ) : (
            <div className="customer-recent-empty">
              <span className="customer-empty-spark" aria-hidden="true">✳</span>
              <strong>No orders just yet</strong>
              <p>When you find something you love, your order details will show up here.</p>
              <Link to="/products" className="customer-text-link">Start exploring <span aria-hidden="true">→</span></Link>
            </div>
          )}
        </aside>
      </section>
    </section>
  )
}

export default CustomerDashboard
