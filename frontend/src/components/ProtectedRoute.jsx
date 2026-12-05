import { Navigate, useLocation } from 'react-router-dom'

function ProtectedRoute({ children, allowedRole }) {
  const location = useLocation()
  const token = localStorage.getItem('access_token')
  const userData = localStorage.getItem('user')

  if (!token || !userData) {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}${location.hash}` }} />
  }

  let user
  try {
    user = JSON.parse(userData)
  } catch {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}${location.hash}` }} />
  }

  if (allowedRole && user.role !== allowedRole) {
    const dashboardByRole = {
      customer: '/customer-dashboard',
      seller: '/seller-dashboard',
      admin: '/admin-dashboard',
    }
    return <Navigate to={dashboardByRole[user.role] || '/login'} replace />
  }

  return children
}

export default ProtectedRoute
