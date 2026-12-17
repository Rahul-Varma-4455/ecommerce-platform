import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getAdminOrders } from '../services/api'

function AdminOrders() {
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadOrders() {
    try {
      const data = await getAdminOrders()
      setOrders(data.orders || [])
    } catch (loadError) {
      setError(loadError.message || 'Could not load orders.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { loadOrders() }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  function refreshOrders() {
    setLoading(true)
    setError('')
    loadOrders()
  }

  return (
    <div className="admin-orders-page">
      <div className="seller-page-header">
        <div><span className="customer-eyebrow">PLATFORM OPERATIONS</span><h1>Order activity</h1><p>Review recent orders and payment states across ShopSphere.</p></div>
        <button className="secondary-button" type="button" onClick={refreshOrders} disabled={loading}>Refresh</button>
      </div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {loading ? <p>Loading recent orders…</p> : orders.length === 0 ? (
        <div className="seller-empty"><h2>No orders yet</h2><p>New marketplace orders will appear here.</p></div>
      ) : (
        <div className="admin-orders-list">
          {orders.map((order) => (
            <article className="admin-order-card" key={order.order_id}>
              <div className="admin-order-heading">
                <div><span className="customer-eyebrow">ORDER #{order.order_id}</span><h2>{order.customer_name}</h2><p>{order.customer_email}</p></div>
                <div className="admin-order-badges"><span className={`order-status status-${order.status}`}>{order.status.replaceAll('_', ' ')}</span><span className={`customer-order-status-badge payment-${order.payment_status}`}>Payment: {order.payment_status.replaceAll('_', ' ')}</span></div>
              </div>
              <div className="admin-order-lines">{order.items.map((item, index) => <div className="admin-order-line" key={`${order.order_id}-${index}`}><span>{item.product_name} <small>× {item.quantity} · {item.seller_name} · {item.fulfillment_status?.replaceAll('_', ' ') || 'unknown'}</small></span><strong>₹{Number(item.subtotal).toLocaleString('en-IN')}</strong></div>)}</div>
              <footer className="admin-order-footer"><span>{order.created_at ? new Date(order.created_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : 'Date unavailable'}</span><strong>Total ₹{Number(order.total_amount).toLocaleString('en-IN')}</strong></footer>
            </article>
          ))}
        </div>
      )}
      <Link to="/admin-dashboard" className="catalog-back-link admin-orders-back">← Back to admin overview</Link>
    </div>
  )
}

export default AdminOrders
