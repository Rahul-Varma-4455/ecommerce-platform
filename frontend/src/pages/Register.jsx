import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { registerUser } from '../services/api'

function Register() {

  const navigate = useNavigate()
  const location = useLocation()

  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleRegister(event) {

    event.preventDefault()

    setError('')
    setLoading(true)

    try {

      await registerUser(
        name.trim(),
        email.trim(),
        password
      )

      navigate('/login', { state: { ...location.state, registered: true } })

    } catch (err) {

      setError(err.message)

    } finally {

      setLoading(false)

    }
  }

  return (
    <div className="auth-page">

      <div className="auth-card">

        <h1>Create Account</h1>

        <p>Join ShopSphere today.</p>

        <form onSubmit={handleRegister}>

          <label>Name</label>

          <input
            type="text"
            placeholder="Enter your name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />

          <label>Email</label>

          <input
            type="email"
            placeholder="Enter your email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />

          <label>Password</label>

          <input
            type="password"
            placeholder="Create a password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
          />

          <button
            type="submit"
            className="primary-button"
            disabled={loading}
          >
            {loading ? 'Creating account...' : 'Register'}
          </button>

          {error && (
            <p
              role="alert"
              style={{ color: 'red' }}
            >
              {error}
            </p>
          )}

        </form>

      </div>

    </div>
  )
}

export default Register
