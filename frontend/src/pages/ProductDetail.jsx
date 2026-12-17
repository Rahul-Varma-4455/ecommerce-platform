import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { addToCart, getProductDetails, getProductImageUrl } from '../services/api'

function ProductDetail() {
  const { productId } = useParams()
  const location = useLocation()
  const catalogReturn = location.state?.catalogFrom || location.state?.from || '/products'
  const navigate = useNavigate()
  const [product, setProduct] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState(location.state?.notice || '')
  const [messageType, setMessageType] = useState(location.state?.noticeType || 'success')
  const [quantity, setQuantity] = useState(1)
  const [adding, setAdding] = useState(false)

  useEffect(() => {
    let active = true
    getProductDetails(productId)
      .then((data) => { if (active) setProduct(data) })
      .catch((loadError) => { if (active) setError(loadError.message) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [productId])

  async function handleAddToCart() {
    const token = localStorage.getItem('access_token')
    let user = null
    try { user = JSON.parse(localStorage.getItem('user') || 'null') } catch { /* Treat malformed session data as signed out. */ }
    if (!token || !user) {
      navigate('/login', { state: { from: `${location.pathname}${location.search}`, catalogFrom: catalogReturn, addProductId: Number(productId), addQuantity: quantity } })
      return
    }
    if (user.role !== 'customer') {
      setMessage('Shopping carts are available to customer accounts.')
      return
    }
    setAdding(true)
    setMessage('')
    setMessageType('success')
    try {
      await addToCart(Number(productId), quantity)
      setMessage('Added to your cart.')
    } catch (addError) {
      setMessageType('error')
      setMessage(addError.message || 'Could not add this product to your cart.')
    } finally {
      setAdding(false)
    }
  }

  const displayedProduct = product?.id === Number(productId) ? product : null
  if (loading || (!displayedProduct && !error)) return <div className="product-detail-page"><p>Loading product…</p></div>
  if (error || !displayedProduct) {
    return (
      <div className="product-detail-page">
        <Link to={catalogReturn} className="catalog-back-link">← Back to products</Link>
        <div className="catalog-empty-state"><h1>We couldn’t find that product</h1><p>{error || 'It may have been removed or is no longer available.'}</p><Link to={catalogReturn} className="primary-button">Browse products</Link></div>
      </div>
    )
  }

  const maxQuantity = Math.max(1, displayedProduct.stock_quantity)
  return (
    <div className="product-detail-page">
      <Link to={catalogReturn} className="catalog-back-link">← Back to products</Link>
      <section className="product-detail-layout">
        <div className="product-detail-image">
          {displayedProduct.image_url ? <img src={getProductImageUrl(displayedProduct.image_url)} alt={displayedProduct.name} /> : <span aria-hidden="true">🛍️</span>}
        </div>
        <div className="product-detail-copy">
          <span className="customer-eyebrow">{displayedProduct.category_name || 'SHOPSPHERE FIND'}</span>
          <h1>{displayedProduct.name}</h1>
          <p className="product-detail-price">₹{Number(displayedProduct.price).toLocaleString('en-IN')}</p>
          <p className="product-detail-description">{displayedProduct.description || 'A thoughtful find from the ShopSphere collection.'}</p>
          <p className={`product-stock-note ${displayedProduct.stock_quantity > 0 ? 'is-available' : 'is-unavailable'}`}>
            {displayedProduct.stock_quantity > 0 ? `${displayedProduct.stock_quantity} in stock` : 'Currently out of stock'}
          </p>
          <div className="product-detail-seller"><span>Sold by</span><strong>{displayedProduct.seller_name}</strong></div>
          {displayedProduct.stock_quantity > 0 && (
            <div className="product-detail-purchase">
              <label htmlFor="product-quantity">Quantity</label>
              <input id="product-quantity" type="number" min="1" max={maxQuantity} value={quantity} onChange={(event) => setQuantity(Math.min(maxQuantity, Math.max(1, Number(event.target.value) || 1)))} />
              <button className="primary-button" type="button" onClick={handleAddToCart} disabled={adding}>{adding ? 'Adding…' : 'Add to cart'}</button>
            </div>
          )}
          {message && <p className={`${messageType === 'error' ? 'error-message' : 'success-message'} product-detail-message`} role={messageType === 'error' ? 'alert' : 'status'}>{message} {messageType === 'success' && <Link to="/cart">View cart</Link>}</p>}
          <div className="product-detail-assurance"><span aria-hidden="true">✓</span><span>Secure checkout with payment confirmation</span></div>
        </div>
      </section>
    </div>
  )
}

export default ProductDetail
