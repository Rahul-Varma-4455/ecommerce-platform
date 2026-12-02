import { Link } from 'react-router-dom'

function SellerDashboard() {
  return (
    <div className="dashboard-page">
      <h1>Seller Dashboard</h1>

      <p>
        Welcome to your ShopSphere seller dashboard.
      </p>
      
      <div className="dashboard-actions">
        <Link to="/seller/products" className="dashboard-card">
          <span className="dashboard-card-icon" aria-hidden="true">◇</span>
          <h2>My Products</h2>
          <p>Manage your products.</p>
          <span className="dashboard-card-arrow" aria-hidden="true">↗</span>
        </Link>

        <Link to="/seller/inventory" className="dashboard-card">
          <span className="dashboard-card-icon" aria-hidden="true">▦</span>
          <h2>Inventory</h2>
          <p>Manage stock and low-stock alerts.</p>
          <span className="dashboard-card-arrow" aria-hidden="true">↗</span>
        </Link>

        <Link to="/seller/orders" className="dashboard-card">
          <span className="dashboard-card-icon" aria-hidden="true">⇄</span>
          <h2>Orders</h2>
          <p>View and manage customer orders.</p>
          <span className="dashboard-card-arrow" aria-hidden="true">↗</span>
        </Link>
      </div>
    </div>
  )
  
}

export default SellerDashboard

