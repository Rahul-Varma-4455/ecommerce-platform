import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  createCustomerAddress,
  deleteCustomerAddress,
  getCurrentUser,
  getCustomerAddresses,
  setDefaultCustomerAddress,
  updateCurrentUser,
} from '../services/api'

const EMPTY_ADDRESS = {
  label: 'Home', recipient_name: '', phone: '', address_line1: '', address_line2: '',
  city: '', state: '', postal_code: '', country: 'India', is_default: false,
}

function Account() {
  const [profile, setProfile] = useState({ name: '', email: '' })
  const [addresses, setAddresses] = useState([])
  const [address, setAddress] = useState(EMPTY_ADDRESS)
  const [loading, setLoading] = useState(true)
  const [savingProfile, setSavingProfile] = useState(false)
  const [savingAddress, setSavingAddress] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  async function loadAccount() {
    try {
      const [user, savedAddresses] = await Promise.all([getCurrentUser(), getCustomerAddresses()])
      setProfile({ name: user.name || '', email: user.email || '' })
      setAddresses(savedAddresses)
    } catch (loadError) {
      setError(loadError.message || 'Could not load your account.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { loadAccount() }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  async function saveProfile(event) {
    event.preventDefault()
    setSavingProfile(true)
    setError('')
    setMessage('')
    try {
      const user = await updateCurrentUser({ name: profile.name.trim(), email: profile.email.trim() })
      setProfile({ name: user.name, email: user.email })
      setMessage('Your profile has been updated.')
    } catch (saveError) {
      setError(saveError.message || 'Could not update your profile.')
    } finally {
      setSavingProfile(false)
    }
  }

  async function saveAddress(event) {
    event.preventDefault()
    setSavingAddress(true)
    setError('')
    setMessage('')
    try {
      await createCustomerAddress({
        ...address,
        recipient_name: address.recipient_name.trim(),
        phone: address.phone.trim(),
        address_line1: address.address_line1.trim(),
        address_line2: address.address_line2.trim() || null,
        city: address.city.trim(),
        state: address.state.trim(),
        postal_code: address.postal_code.trim(),
      })
      setAddress(EMPTY_ADDRESS)
      setMessage('Delivery address saved.')
      await loadAccount()
    } catch (saveError) {
      setError(saveError.message || 'Could not save this address.')
    } finally {
      setSavingAddress(false)
    }
  }

  async function makeDefault(addressId) {
    setError('')
    setMessage('')
    try {
      await setDefaultCustomerAddress(addressId)
      setMessage('Default delivery address updated.')
      await loadAccount()
    } catch (saveError) {
      setError(saveError.message || 'Could not update the default address.')
    }
  }

  async function removeAddress(addressId) {
    setError('')
    setMessage('')
    try {
      await deleteCustomerAddress(addressId)
      setMessage('Delivery address removed.')
      await loadAccount()
    } catch (saveError) {
      setError(saveError.message || 'Could not remove this address.')
    }
  }

  if (loading) return <div className="account-page"><h1>Your account</h1><p>Loading account details…</p></div>

  return (
    <div className="account-page">
      <div className="seller-page-header"><div><span className="customer-eyebrow">YOUR PROFILE</span><h1>Your account</h1><p>Manage your profile and the places you shop from.</p></div><Link to="/customer-dashboard" className="secondary-button">Back to dashboard</Link></div>
      {error && <p className="error-message" role="alert">{error}</p>}
      {message && <p className="success-message" role="status">{message}</p>}

      <section className="account-panel">
        <div className="account-panel-heading"><span className="account-panel-icon">♙</span><div><h2>Profile information</h2><p>Update the name and email used on your account.</p></div></div>
        <form className="account-profile-form" onSubmit={saveProfile}>
          <label>Full name<input value={profile.name} onChange={(event) => setProfile((current) => ({ ...current, name: event.target.value }))} minLength="2" required autoComplete="name" /></label>
          <label>Email address<input type="email" value={profile.email} onChange={(event) => setProfile((current) => ({ ...current, email: event.target.value }))} required autoComplete="email" /></label>
          <button className="primary-button" type="submit" disabled={savingProfile}>{savingProfile ? 'Saving…' : 'Save profile'}</button>
        </form>
      </section>

      <section className="account-addresses-layout">
        <div className="account-panel">
          <div className="account-panel-heading"><span className="account-panel-icon account-panel-icon-warm">⌂</span><div><h2>Saved delivery addresses</h2><p>Choose a default or remove an address you no longer use.</p></div></div>
          {addresses.length === 0 ? <div className="account-address-empty"><p>No saved addresses yet. Add one to make checkout quicker next time.</p></div> : (
            <div className="account-address-list">
              {addresses.map((item) => (
                <article className="account-address-card" key={item.id}>
                  <div className="account-address-card-heading"><div><strong>{item.label}</strong>{item.is_default && <span className="account-default-badge">Default</span>}</div><button className="account-remove-link" type="button" onClick={() => removeAddress(item.id)}>Remove</button></div>
                  <p><strong>{item.recipient_name}</strong> · {item.phone}<br />{item.address_line1}{item.address_line2 ? `, ${item.address_line2}` : ''}<br />{item.city}, {item.state} {item.postal_code}<br />{item.country}</p>
                  {!item.is_default && <button type="button" className="customer-text-link account-default-button" onClick={() => makeDefault(item.id)}>Set as default →</button>}
                </article>
              ))}
            </div>
          )}
        </div>

        <div className="account-panel">
          <div className="account-panel-heading"><span className="account-panel-icon">＋</span><div><h2>Add an address</h2><p>We’ll offer saved addresses at checkout.</p></div></div>
          <form className="account-address-form" onSubmit={saveAddress}>
            <label>Address label<input value={address.label} onChange={(event) => setAddress((current) => ({ ...current, label: event.target.value }))} required maxLength="40" placeholder="Home, Work…" /></label>
            <label>Recipient name<input value={address.recipient_name} onChange={(event) => setAddress((current) => ({ ...current, recipient_name: event.target.value }))} required minLength="2" autoComplete="name" /></label>
            <label>Phone<input type="tel" value={address.phone} onChange={(event) => setAddress((current) => ({ ...current, phone: event.target.value }))} required minLength="7" autoComplete="tel" /></label>
            <label className="account-field-wide">Address line 1<input value={address.address_line1} onChange={(event) => setAddress((current) => ({ ...current, address_line1: event.target.value }))} required minLength="3" autoComplete="address-line1" /></label>
            <label className="account-field-wide">Address line 2 <span>(optional)</span><input value={address.address_line2} onChange={(event) => setAddress((current) => ({ ...current, address_line2: event.target.value }))} autoComplete="address-line2" /></label>
            <label>City<input value={address.city} onChange={(event) => setAddress((current) => ({ ...current, city: event.target.value }))} required minLength="2" autoComplete="address-level2" /></label>
            <label>State<input value={address.state} onChange={(event) => setAddress((current) => ({ ...current, state: event.target.value }))} required minLength="2" autoComplete="address-level1" /></label>
            <label>Postal code<input value={address.postal_code} onChange={(event) => setAddress((current) => ({ ...current, postal_code: event.target.value }))} required minLength="3" autoComplete="postal-code" /></label>
            <label>Country<input value={address.country} onChange={(event) => setAddress((current) => ({ ...current, country: event.target.value }))} required minLength="2" autoComplete="country-name" /></label>
            <label className="account-default-checkbox"><input type="checkbox" checked={address.is_default} onChange={(event) => setAddress((current) => ({ ...current, is_default: event.target.checked }))} /> Make this my default address</label>
            <button type="submit" className="primary-button" disabled={savingAddress}>{savingAddress ? 'Saving…' : 'Save address'}</button>
          </form>
        </div>
      </section>
    </div>
  )
}

export default Account
