import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { addToCart, getCategories, getProductImageUrl, getProducts } from '../services/api'

const PAGE_SIZE = 20

function Products() {
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const query = searchParams.get('search') || ''
  const categoryId = searchParams.get('category_id') || ''
  const minPrice = searchParams.get('min_price') || ''
  const maxPrice = searchParams.get('max_price') || ''
  const sortBy = searchParams.get('sort_by') || 'newest'
  const page = Math.max(1, Number(searchParams.get('page')) || 1)
  const catalogReturn = `${location.pathname}${location.search}`

  const [search, setSearch] = useState(query)
  const [categoryFilter, setCategoryFilter] = useState(categoryId)
  const [minPriceFilter, setMinPriceFilter] = useState(minPrice)
  const [maxPriceFilter, setMaxPriceFilter] = useState(maxPrice)
  const [sortFilter, setSortFilter] = useState(sortBy)
  const [products, setProducts] = useState([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [categories, setCategories] = useState([])
  const [loadedKey, setLoadedKey] = useState('')
  const [error, setError] = useState('')
  const [cartMessage, setCartMessage] = useState(location.state?.notice || '')
  const [cartMessageType, setCartMessageType] = useState(location.state?.noticeType || 'success')
  const [addingProductId, setAddingProductId] = useState(null)
  const filterKey = JSON.stringify([query, categoryId, minPrice, maxPrice, sortBy, page])
  const loading = loadedKey !== filterKey

  useEffect(() => {
    let active = true
    getCategories()
      .then((data) => { if (active) setCategories(data) })
      .catch(() => { if (active) setCategories([]) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    let active = true
    getProducts({ search: query, categoryId, minPrice, maxPrice, sortBy, page })
      .then((result) => {
        if (!active) return
        setSearch(query)
        setCategoryFilter(categoryId)
        setMinPriceFilter(minPrice)
        setMaxPriceFilter(maxPrice)
        setSortFilter(sortBy)
        setProducts(result.products || [])
        setTotal(result.total || 0)
        setHasNext(Boolean(result.has_next))
        setError('')
      })
      .catch((loadError) => { if (active) setError(loadError.message) })
      .finally(() => { if (active) setLoadedKey(filterKey) })
    return () => { active = false }
  }, [query, categoryId, minPrice, maxPrice, sortBy, page, filterKey])

  function applyFilters(event) {
    event.preventDefault()
    setError('')
    const next = new URLSearchParams()
    if (search.trim()) next.set('search', search.trim())
    if (categoryFilter) next.set('category_id', categoryFilter)
    if (minPriceFilter) next.set('min_price', minPriceFilter)
    if (maxPriceFilter) next.set('max_price', maxPriceFilter)
    if (sortFilter !== 'newest') next.set('sort_by', sortFilter)
    setSearchParams(next)
  }

  function clearFilters() {
    setError('')
    setSearch('')
    setCategoryFilter('')
    setMinPriceFilter('')
    setMaxPriceFilter('')
    setSortFilter('newest')
    setSearchParams({})
  }

  function changePage(nextPage) {
    setError('')
    const next = new URLSearchParams(searchParams)
    if (nextPage <= 1) next.delete('page')
    else next.set('page', String(nextPage))
    setSearchParams(next)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  async function handleAddToCart(productId) {
    const token = localStorage.getItem('access_token')
    let user = null
    try { user = JSON.parse(localStorage.getItem('user') || 'null') } catch { /* Treat malformed session data as signed out. */ }

    if (!token || !user) {
      navigate('/login', {
        state: {
          from: `${window.location.pathname}${window.location.search}`,
          addProductId: productId,
        },
      })
      return
    }
    if (user.role !== 'customer') {
      setCartMessage('Shopping carts are available to customer accounts.')
      return
    }

    setAddingProductId(productId)
    setCartMessage('')
    setCartMessageType('success')
    try {
      await addToCart(productId, 1)
      setCartMessage('Added to your cart. You can keep browsing or view your cart.')
    } catch (addError) {
      setCartMessageType('error')
      setCartMessage(addError.message || 'Could not add this item to your cart.')
    } finally {
      setAddingProductId(null)
    }
  }

  return (
    <div className="products-page">
      <div className="products-header">
        <span className="customer-eyebrow">THE SHOPSPHERE COLLECTION</span>
        <h1>Find your next favorite</h1>
        <p>Search the catalog, narrow it down, and explore the details.</p>
      </div>

      <form className="product-filters" onSubmit={applyFilters}>
        <label className="catalog-search-field">
          <span className="sr-only">Search products</span>
          <input type="search" placeholder="Search products or descriptions…" value={search} onChange={(event) => setSearch(event.target.value)} />
        </label>
        <label>
          <span className="sr-only">Category</span>
          <select value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}>
            <option value="">All categories</option>
            {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
          </select>
        </label>
        <label>
          <span className="sr-only">Minimum price</span>
          <input type="number" min="0" placeholder="Min price" value={minPriceFilter} onChange={(event) => setMinPriceFilter(event.target.value)} />
        </label>
        <label>
          <span className="sr-only">Maximum price</span>
          <input type="number" min="0" placeholder="Max price" value={maxPriceFilter} onChange={(event) => setMaxPriceFilter(event.target.value)} />
        </label>
        <label>
          <span className="sr-only">Sort products</span>
          <select value={sortFilter} onChange={(event) => setSortFilter(event.target.value)}>
            <option value="newest">Newest</option>
            <option value="price_asc">Price: low to high</option>
            <option value="price_desc">Price: high to low</option>
            <option value="name">Name: A to Z</option>
          </select>
        </label>
        <button className="primary-button" type="submit">Search</button>
        <button className="clear-button" type="button" onClick={clearFilters}>Clear</button>
      </form>

      {cartMessage && <p className={`${cartMessageType === 'error' ? 'error-message' : 'success-message'} catalog-message`} role={cartMessageType === 'error' ? 'alert' : 'status'}>{cartMessage} {cartMessageType !== 'error' && <Link to="/cart">View cart →</Link>}</p>}
      {error && <p className="error-message" role="alert">{error}</p>}
      <div className="catalog-results-heading" aria-live="polite">
        <span>{loading ? 'Finding products…' : `${total} product${total === 1 ? '' : 's'} found`}</span>
        {page > 1 && <span>Page {page}</span>}
      </div>

      {loading ? (
        <div className="catalog-empty-state"><span className="catalog-loading-mark" aria-hidden="true">✳</span><p>Finding pieces you’ll love…</p></div>
      ) : products.length === 0 ? (
        <div className="catalog-empty-state">
          <span className="catalog-loading-mark" aria-hidden="true">⌕</span>
          <h2>No products found</h2>
          <p>Try another search or clear a filter to see more of the collection.</p>
          <button className="clear-button" type="button" onClick={clearFilters}>Clear filters</button>
        </div>
      ) : (
        <div className="product-grid">
          {products.map((product) => (
            <article className="product-card" key={product.id}>
              <Link className="catalog-product-image product-image" to={`/products/${product.id}`} state={{ from: catalogReturn }} aria-label={`View ${product.name}`}>
                {product.image_url ? <img src={getProductImageUrl(product.image_url)} alt={product.name} loading="lazy" /> : <span aria-hidden="true">🛍️</span>}
              </Link>
              <div className="product-info">
                <Link className="catalog-product-title" to={`/products/${product.id}`} state={{ from: catalogReturn }}><h2>{product.name}</h2></Link>
                <p className="product-description">{product.description}</p>
                <p className="product-price">₹{Number(product.price).toLocaleString('en-IN')}</p>
                <div className="catalog-card-actions">
                  <Link className="secondary-button" to={`/products/${product.id}`} state={{ from: catalogReturn }}>View details</Link>
                  <button className="primary-button" type="button" onClick={() => handleAddToCart(product.id)} disabled={addingProductId === product.id}>
                    {addingProductId === product.id ? 'Adding…' : 'Add to cart'}
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {!loading && total > PAGE_SIZE && (
        <nav className="catalog-pagination" aria-label="Product pages">
          <button className="clear-button" type="button" onClick={() => changePage(page - 1)} disabled={page <= 1}>Previous</button>
          <span>Page {page} of {Math.ceil(total / PAGE_SIZE)}</span>
          <button className="clear-button" type="button" onClick={() => changePage(page + 1)} disabled={!hasNext}>Next</button>
        </nav>
      )}
    </div>
  )
}

export default Products
