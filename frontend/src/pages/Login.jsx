import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { addToCart, getCurrentUser, loginUser } from '../services/api'

function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const [loading, setLoading] = useState(false)

  async function handleLogin(event) {
    event.preventDefault()

    setError('')
    setSuccess('')
    setLoading(true)

    try {

      const data = await loginUser(email, password)

      localStorage.setItem(
      'access_token',
       data.access_token
       )

       const user = await getCurrentUser()

       localStorage.setItem(
        'user',
        JSON.stringify(user)
        )

      const roleHome = {
        customer: '/customer-dashboard',
        seller: '/seller-dashboard',
        admin: '/admin-dashboard',
      }[user.role]
      if (!roleHome) throw new Error('Unknown user role')

      const requestedPath = location.state?.from
      const returnPath = typeof requestedPath === 'string'
        ? requestedPath
        : requestedPath?.pathname
          ? `${requestedPath.pathname}${requestedPath.search || ''}${requestedPath.hash || ''}`
          : ''
      const safeReturnPath = returnPath.startsWith('/') && !returnPath.startsWith('//')
        ? returnPath
        : ''

      if (user.role === 'customer' && location.state?.addProductId) {
        let notice
        try {
          await addToCart(
            Number(location.state.addProductId),
            Math.max(1, Number(location.state.addQuantity) || 1),
          )
          notice = { notice: 'Added to your cart after signing in.', noticeType: 'success', catalogFrom: location.state?.catalogFrom }
        } catch (addError) {
          notice = { notice: addError.message || 'Signed in, but the item could not be added.', noticeType: 'error', catalogFrom: location.state?.catalogFrom }
        }
        navigate(safeReturnPath || '/cart', { replace: true, state: notice })
      } else {
        navigate(user.role === 'customer' && safeReturnPath ? safeReturnPath : roleHome, { replace: true })
      }

    } catch (error) {

      setError(error.message)

    } finally {

      setLoading(false)

    }
  }

  return (
    <div className="auth-page">

      <div className="auth-card">

        <h1>Welcome Back</h1>

        <p>
          Login to your ShopSphere account.
        </p>

        {location.state?.registered && (
          <p className="success-message">Your account is ready. Sign in to continue.</p>
        )}

        <form onSubmit={handleLogin}>

          <label>
            Email
          </label>

          <input
            type="email"
            placeholder="Enter your email"
            value={email}
            onChange={(event) =>
              setEmail(event.target.value)
            }
            required
          />

          <label>
            Password
          </label>

          <input
            type="password"
            placeholder="Enter your password"
            value={password}
            onChange={(event) =>
              setPassword(event.target.value)
            }
            required
          />

          <button
            type="submit"
            className="primary-button"
            disabled={loading}
          >
            {loading ? 'Logging in...' : 'Login'}
          </button>

        </form>

        <p className="auth-switch-copy">New to ShopSphere? <Link to="/register" state={location.state}>Create an account</Link></p>

        {error && (
          <p className="error-message">
            {error}
          </p>
        )}

        {success && (
          <p className="success-message">
            {success}
          </p>
        )}

      </div>

    </div>
  )
}

export default Login
