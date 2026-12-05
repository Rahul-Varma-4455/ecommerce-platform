import CustomerDashboard from './pages/CustomerDashboard'
import { useEffect, useState } from 'react'
import SellerDashboard from './pages/SellerDashboard'
import AdminDashboard from './pages/AdminDashboard'
import ProtectedRoute from './components/ProtectedRoute'
import Products from './pages/Products' 
import Cart from './pages/Cart'
import Checkout from './pages/Checkout'
import OrderSuccess from './pages/OrderSuccess'
import Orders from './pages/Orders'  
import SellerProducts from './pages/SellerProducts'
import SellerProductForm from './pages/SellerProductForm'
import SellerInventory from './pages/SellerInventory'
import SellerOrders from './pages/SellerOrders'
import AdminProducts from './pages/AdminProducts'
import AdminUsers from './pages/AdminUsers'
import AdminAnalytics from './pages/AdminAnalytics'
import ProductDetail from './pages/ProductDetail'
import AdminOrders from './pages/AdminOrders'
import Account from './pages/Account'
import Support from './pages/Support'
import AdminSupport from './pages/AdminSupport'

import { Link, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import './App.css'

import Home from './pages/Home'
import Login from './pages/Login'
import Register from './pages/Register'
import LogoutButton from './components/LogoutButton'
import { getCart } from './services/api'

function MainNavigation() {
  const location = useLocation()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [cartCount, setCartCount] = useState(0)
  let user = null
  try { user = JSON.parse(localStorage.getItem('user') || 'null') } catch { /* Recover cleanly from invalid saved session data. */ }

  useEffect(() => {
    let active = true
    async function refreshCartCount() {
      if (user?.role !== 'customer') {
        if (active) setCartCount(0)
        return
      }
      try {
        const cart = await getCart()
        if (active) setCartCount(cart.items?.reduce((count, item) => count + item.quantity, 0) || 0)
      } catch {
        if (active) setCartCount(0)
      }
    }
    refreshCartCount()
    window.addEventListener('shopsphere:cart-updated', refreshCartCount)
    return () => {
      active = false
      window.removeEventListener('shopsphere:cart-updated', refreshCartCount)
    }
  }, [location.pathname, user?.role])

  function submitSearch(event) {
    event.preventDefault()
    const value = search.trim()
    navigate(value ? `/products?search=${encodeURIComponent(value)}` : '/products')
    setSearch('')
  }

  const dashboardPath = {
    customer: '/customer-dashboard',
    seller: '/seller-dashboard',
    admin: '/admin-dashboard',
  }[user?.role]

  return (
    <nav className="navbar" aria-label="Main navigation">
      <div className="logo"><Link to="/">ShopSphere</Link></div>
      <div className="nav-links">
        <NavLink to="/" end>Home</NavLink>
        <NavLink to="/products">Shop</NavLink>
        <form className="nav-search" role="search" onSubmit={submitSearch}>
          <label className="sr-only" htmlFor="site-search">Search products</label>
          <input id="site-search" type="search" placeholder="Search the store" value={search} onChange={(event) => setSearch(event.target.value)} />
          <button type="submit" aria-label="Search">⌕</button>
        </form>
        {user?.role === 'customer' && <>
          <NavLink to="/cart">Cart <span className="nav-cart-count">{cartCount}</span></NavLink>
          <NavLink to="/orders">My orders</NavLink>
          <NavLink to="/account">Account</NavLink>
          <NavLink to="/support">Help</NavLink>
        </>}
        {user?.role === 'seller' && <>
          <NavLink to="/seller/products">Products</NavLink>
          <NavLink to="/seller/inventory">Inventory</NavLink>
          <NavLink to="/seller/orders">Orders</NavLink>
          <NavLink to="/support">Help</NavLink>
        </>}
        {user?.role === 'admin' && <>
          <NavLink to="/admin/products">Review</NavLink>
          <NavLink to="/admin/orders">Orders</NavLink>
          <NavLink to="/admin/support">Support</NavLink>
          <NavLink to="/admin/users">Users</NavLink>
          <NavLink to="/admin/analytics">Analytics</NavLink>
        </>}
        {dashboardPath && <NavLink to={dashboardPath}>Dashboard</NavLink>}
        {!user ? <>
          <NavLink to="/login">Login</NavLink>
          <NavLink to="/register" className="nav-register">Get started</NavLink>
        </> : <LogoutButton />}
      </div>
    </nav>
  )
}

function App() {
  return (
    <div className="app">
      <MainNavigation />

      <main>

        <Routes>

          <Route
            path="/"
            element={<Home />}
          />

          <Route
            path="/login"
            element={<Login />}
          />

          <Route
            path="/register"
            element={<Register />}
          />
           <Route
            path="/customer-dashboard"
             element={
                <ProtectedRoute allowedRole="customer">
                   <CustomerDashboard />
                </ProtectedRoute>
              }
           />
          <Route
            path="/account"
            element={
              <ProtectedRoute allowedRole="customer">
                <Account />
              </ProtectedRoute>
            }
          />

          <Route
           path="/seller-dashboard"
              element={
               <ProtectedRoute allowedRole="seller">
                 <SellerDashboard />
                </ProtectedRoute>
              }
            />

          <Route
           path="/admin-dashboard"
             element={
              <ProtectedRoute allowedRole="admin">
                <AdminDashboard />
               </ProtectedRoute>
              }
          />
          <Route
           path="/products"
           element={<Products />}
          /> 
          <Route path="/products/:productId" element={<ProductDetail />} />
          <Route
            path="/support"
            element={<ProtectedRoute><Support /></ProtectedRoute>}
          />

          <Route path="/cart" element={
            <ProtectedRoute allowedRole="customer">
            <Cart />
            </ProtectedRoute>
          } />
          
          <Route
              path="/checkout"
              element={
                 <ProtectedRoute allowedRole="customer">
                   <Checkout />
                 </ProtectedRoute>
              }
          />
          <Route
              path="/order-success"
              element={
                 <ProtectedRoute allowedRole="customer">
                 <OrderSuccess />
                 </ProtectedRoute>
                }
           />

           <Route
              path="/orders"
              element={
             <ProtectedRoute allowedRole="customer">
              <Orders />
             </ProtectedRoute>
              }
            />

          <Route
            path="/seller/products"
            element={
              <ProtectedRoute allowedRole="seller">
                <SellerProducts />
              </ProtectedRoute>
            }
          />

          <Route
            path="/seller/products/new"
            element={
              <ProtectedRoute allowedRole="seller">
               <SellerProductForm />
              </ProtectedRoute>
             }
          />

          <Route
            path="/seller/products/:productId/edit"
            element={
              <ProtectedRoute allowedRole="seller">
               <SellerProductForm />
             </ProtectedRoute>
            }
          />

          <Route
           path="/seller/inventory"
           element={
            <ProtectedRoute allowedRole="seller">
              <SellerInventory />
            </ProtectedRoute>
            }
          />
          <Route
            path="/seller/orders"
            element={
             <ProtectedRoute allowedRole="seller">
              <SellerOrders />
             </ProtectedRoute>
            }
          />
          <Route
            path="/admin/products"
            element={
              <ProtectedRoute allowedRole="admin">
               <AdminProducts />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/orders"
            element={
              <ProtectedRoute allowedRole="admin">
                <AdminOrders />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/support"
            element={
              <ProtectedRoute allowedRole="admin">
                <AdminSupport />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/users"
            element={
             <ProtectedRoute allowedRole="admin">
              <AdminUsers />
             </ProtectedRoute>
            }
          />
          <Route
            path="/admin/analytics"
            element={
              <ProtectedRoute allowedRole="admin">
                <AdminAnalytics />
             </ProtectedRoute>
            }
          />

        </Routes>

      </main>

      <footer className="footer">
        <p>
          © 2026 ShopSphere. All rights reserved.
        </p>
      </footer>

    </div>
  )
}

export default App

