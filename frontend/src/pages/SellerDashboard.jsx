import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getLowStockProducts, getSellerInventory, getSellerOrders, getSellerProducts } from '../services/api'

function SellerDashboard() {
  const [summary, setSummary] = useState({ products: [], orders: [], lowStock: [], inventory: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function loadSummary() {
    try {
      const [products, orderData, inventory, lowStock] = await Promise.all([
        getSellerProducts(), getSellerOrders(), getSellerInventory(), getLowStockProducts(),
      ])
      setSummary({ products, orders: orderData.orders || [], inventory, lowStock })
    } catch (loadError) {
      setError(loadError.message || 'Could not load your seller overview.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { loadSummary() }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  function retrySummary() {
    setLoading(true)
    setError('')
    loadSummary()
  }

  const uniqueOrders = [...new Map(summary.orders.map((order) => [order.order_id, order])).values()]
  const attentionOrders = uniqueOrders.filter((order) => ['placed', 'confirmed'].includes(order.order_status))
  const pendingListings = summary.products.filter((product) => product.approval_status === 'pending').length

  return (
    <div className="role-dashboard-page">
      <header className="role-dashboard-header">
        <div><span className="customer-eyebrow">SELLER WORKSPACE</span><h1>Good to see you.</h1><p>Here’s what needs your attention in your shop.</p></div>
        <Link to="/seller/products/new" className="primary-button">+ Add product</Link>
      </header>

      {error && <div className="error-message role-dashboard-error" role="alert"><span>{error}</span><button type="button" className="clear-button" onClick={retrySummary}>Try again</button></div>}

      <section className="role-dashboard-stats" aria-label="Seller overview">
        <article><span className="role-stat-icon">◇</span><span>My products</span><strong>{loading ? '—' : summary.products.length}</strong><small>{pendingListings} awaiting review</small></article>
        <article><span className="role-stat-icon role-stat-icon-warm">⇄</span><span>Orders to process</span><strong>{loading ? '—' : attentionOrders.length}</strong><small>Placed or confirmed</small></article>
        <article><span className="role-stat-icon role-stat-icon-blue">▦</span><span>Low stock</span><strong>{loading ? '—' : summary.lowStock.length}</strong><small>Products at reorder level</small></article>
        <article><span className="role-stat-icon role-stat-icon-purple">▤</span><span>Inventory items</span><strong>{loading ? '—' : summary.inventory.length}</strong><small>Products with stock records</small></article>
      </section>

      <section className="role-dashboard-workspace">
        <div className="role-work-queue">
          <div className="role-section-title"><div><span className="customer-eyebrow">YOUR NEXT STEPS</span><h2>Shop operations</h2></div></div>
          <Link to="/seller/orders" className="role-work-link"><span className="role-work-icon">⇄</span><span><strong>Process orders</strong><small>{loading ? 'Loading order activity' : attentionOrders.length ? `${attentionOrders.length} order${attentionOrders.length === 1 ? '' : 's'} ready for an update` : 'No orders are waiting right now'}</small></span><b>→</b></Link>
          <Link to="/seller/products" className="role-work-link"><span className="role-work-icon role-work-icon-warm">◇</span><span><strong>Manage listings</strong><small>{pendingListings ? `${pendingListings} listing${pendingListings === 1 ? '' : 's'} awaiting admin review` : 'Edit details, prices, and listing status'}</small></span><b>→</b></Link>
          <Link to="/seller/inventory" className="role-work-link"><span className="role-work-icon role-work-icon-blue">▦</span><span><strong>Check inventory</strong><small>{summary.lowStock.length ? `${summary.lowStock.length} product${summary.lowStock.length === 1 ? '' : 's'} need restocking` : 'Review stock levels and reorder points'}</small></span><b>→</b></Link>
        </div>
        <aside className="role-dashboard-note"><span className="role-note-spark" aria-hidden="true">✳</span><span className="customer-eyebrow">SELLER TIP</span><h2>Keep your shop current</h2><p>Accurate stock and clear product details help customers buy with confidence and reduce order delays.</p><Link to="/seller/products/new" className="customer-text-link">Add a product <span aria-hidden="true">→</span></Link></aside>
      </section>
    </div>
  )
}

export default SellerDashboard
