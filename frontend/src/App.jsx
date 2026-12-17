import CustomerDashboard from './pages/CustomerDashboard'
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

import { Link, NavLink, Route, Routes } from 'react-router-dom'
import './App.css'

import Home from './pages/Home'
import Login from './pages/Login'
import Register from './pages/Register'

function App() {
  return (
    <div className="app">

      <nav className="navbar" aria-label="Main navigation">

        <div className="logo">
          <Link to="/">
            ShopSphere
          </Link>
        </div>

        <div className="nav-links">
         <NavLink to="/" end>Home</NavLink>
         <NavLink to="/products">Products</NavLink>
         <NavLink to="/cart">Cart <span aria-hidden="true">🛒</span></NavLink>
         <NavLink to="/orders">My Orders</NavLink>
         <NavLink to="/login">Login</NavLink>
         <NavLink to="/register" className="nav-register">Get started</NavLink>
        </div>

      </nav>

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
