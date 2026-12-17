import { useEffect, useRef, useState } from 'react'
import {
  getAdminProducts, getCategories, getProductImageUrl, getProductReview,
  getReviewDetails, getReviewHistory, getReviewSellers, reviewSelectedProducts, updateProductApproval,
} from '../services/api'
import './ProductReviews.css'

const emptyFilters = { search: '', seller: '', reviewer: '', category_id: '', start: '', end: '', decision: '' }
const dateTime = value => value ? new Date(value).toLocaleString() : 'Not recorded'
const money = value => `₹${Number(value).toLocaleString('en-IN')}`

export default function AdminProducts() {
  const [view, setView] = useState('sellers')
  const [status, setStatus] = useState('pending')
  const [filters, setFilters] = useState(emptyFilters)
  const [draft, setDraft] = useState(emptyFilters)
  const [seller, setSeller] = useState(null)
  const [product, setProduct] = useState(null)
  const [pages, setPages] = useState([null])
  const [limit, setLimit] = useState(25)
  const [data, setData] = useState({})
  const [categories, setCategories] = useState([])
  const [selection, setSelection] = useState([])
  const [detail, setDetail] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [reload, setReload] = useState(0)
  const [loadedKey, setLoadedKey] = useState('')
  const advance = useRef(false)
  const cursor = pages[pages.length - 1]
  const params = { ...filters, limit, cursor, status, seller_id: seller?.id, product_id: product?.id }
  const requestKey = JSON.stringify({ view, params, reload })
  const loading = requestKey !== loadedKey

  useEffect(() => {
    let active = true
    getCategories().then(rows => { if (active) setCategories(rows) }).catch(() => {})
    return () => { active = false }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const { view: currentView, params: query } = JSON.parse(requestKey)
    const request = currentView === 'sellers'
      ? getReviewSellers({ search: query.seller, after: query.cursor || 0, limit: query.limit }, controller.signal)
      : currentView === 'history'
        ? getReviewHistory(query, controller.signal) : getAdminProducts(query, controller.signal)
    request.then(result => {
      if (controller.signal.aborted) return
      setData(result); setError('')
      if (advance.current) {
        advance.current = false
        if (result.products?.length) setDetail({ type: 'product', id: result.products[0].id })
      }
    }).catch(err => {
      if (controller.signal.aborted) return
      setError(err.message); setData({}); advance.current = false
    }).finally(() => { if (!controller.signal.aborted) setLoadedKey(requestKey) })
    return () => controller.abort()
  }, [requestKey])

  function navigate(nextView, nextSeller = null, nextProduct = null) {
    setView(nextView); setSeller(nextSeller); setProduct(nextProduct)
    setFilters(emptyFilters); setDraft(emptyFilters); setPages([null]); setSelection([])
    setError(''); setNotice(''); setDetail(null); setStatus('pending')
  }
  function refresh() { setSelection([]); setReload(value => value + 1) }
  function reviewed(count, next) {
    setNotice(`${count} product${count === 1 ? '' : 's'} reviewed. The decision is saved in Review history.`)
    setDetail(null); advance.current = next; refresh()
  }
  function applyFilters(event) {
    event.preventDefault()
    if (draft.start && draft.end && draft.start > draft.end) { setError('Start date must be on or before end date.'); return }
    setFilters({ ...draft }); setPages([null]); setSelection([]); setError('')
  }
  const rows = data[view === 'sellers' ? 'sellers' : view === 'history' ? 'history' : 'products'] || []
  const pending = view === 'products' && status === 'pending'

  return <div className="review-workspace">
    <header className="seller-page-header"><div><span className="customer-eyebrow">PRODUCT MODERATION</span><h1>Product reviews</h1>
      <p>Review submissions by seller and see decisions made by every administrator.</p></div>
      <button className="secondary-button" onClick={refresh} disabled={loading}>Refresh</button></header>
    <nav className="review-tabs" aria-label="Review views">
      {[['sellers', 'Pending sellers'], ['products', 'All products'], ['history', 'Review history']].map(([value, label]) =>
        <button key={value} aria-pressed={view === value} onClick={() => navigate(value)}>{label}</button>)}
    </nav>
    {seller && <div className="review-context"><strong>{seller.name} · Seller #{seller.id}</strong><span>{seller.email}</span>
      <button onClick={() => navigate('products')}>Clear seller</button></div>}
    {product && <div className="review-context"><strong>History for {product.name} · Product #{product.id}</strong>
      <button onClick={() => navigate('history')}>All history</button></div>}
    {view === 'products' && <div className="review-tabs" aria-label="Product status">
      {['pending', 'approved', 'rejected'].map(value => <button key={value} aria-pressed={status === value}
        onClick={() => {
          setStatus(value); setPages([null]); setSelection([])
          if (value === 'pending') {
            setFilters(previous => ({ ...previous, reviewer: '' }))
            setDraft(previous => ({ ...previous, reviewer: '' }))
          }
        }}>
        {value} {data.counts && `(${data.counts[value]})`}</button>)}
    </div>}
    <form className="review-filters" onSubmit={applyFilters}>
      {view !== 'sellers' && <label>Product name starts with / ID<input value={draft.search} maxLength={200}
        onChange={e => setDraft({ ...draft, search: e.target.value })} placeholder="e.g. Laptop or 123" /></label>}
      {!seller && <label>Seller name starts with / ID<input value={draft.seller} maxLength={100}
        onChange={e => setDraft({ ...draft, seller: e.target.value })} placeholder="e.g. ABC or 17" /></label>}
      {view !== 'sellers' && <>
        {(view === 'history' || status !== 'pending') && <label>Admin name starts with / ID<input value={draft.reviewer} maxLength={100}
          onChange={e => setDraft({ ...draft, reviewer: e.target.value })} /></label>}
        {view === 'products' && <label>Category<select value={draft.category_id} onChange={e => setDraft({ ...draft, category_id: e.target.value })}>
          <option value="">All categories</option>{categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>}
        {view === 'history' && <label>Decision<select value={draft.decision} onChange={e => setDraft({ ...draft, decision: e.target.value })}>
          <option value="">All decisions</option><option value="approved">Approved</option><option value="rejected">Rejected</option></select></label>}
        <label>{view === 'history' ? 'Reviewed from (UTC)' : 'Submitted from (UTC)'}<input type="date" value={draft.start}
          onChange={e => setDraft({ ...draft, start: e.target.value })} /></label>
        <label>Through (UTC)<input type="date" value={draft.end} onChange={e => setDraft({ ...draft, end: e.target.value })} /></label>
      </>}
      <button className="primary-button" type="submit">Apply filters</button>
      <button className="secondary-button" type="button" onClick={() => { setDraft(emptyFilters); setFilters(emptyFilters); setPages([null]); setSelection([]) }}>Reset</button>
    </form>
    {view === 'history' && <p className="review-help">History is read-only. Date filters use the review date; legacy records with unknown dates appear when dates are cleared.</p>}
    {pending && <p className="review-help">Oldest submissions first. Select only products you have reviewed; selections apply to this page.</p>}
    {error && <p role="alert" className="error-message">{error}</p>}
    {notice && <p role="status" className="review-notice">{notice}</p>}
    {pending && selection.length > 0 && <div className="review-selection"><strong>{selection.length} selected</strong>
      <button className="primary-button" disabled={loading} onClick={() => setDetail({ type: 'bulk', items: selection })}>Review selected</button>
      <button onClick={() => setSelection([])}>Clear selection</button></div>}
    <div className="review-table-wrap" aria-busy={loading}>
      {loading ? <p role="status">Loading {view === 'history' ? 'history' : 'review queue'}…</p> : rows.length === 0
        ? <div className="review-empty"><h2>No matching {view === 'sellers' ? 'sellers awaiting review' : view === 'history' ? 'review records' : 'products'}</h2>
          <p>Try changing the filters, returning to the previous page, or refreshing.</p></div>
        : <table className="review-table"><thead>
          {view === 'sellers' ? <tr><th>Seller</th><th>Pending products</th><th>Oldest submission</th><th>Action</th></tr>
            : view === 'history' ? <tr><th>Product / version</th><th>Seller</th><th>Decision</th><th>Reviewed by</th><th>Reviewed on</th><th>Details</th></tr>
              : <tr>{pending && <th><span className="review-sr-only">Select</span></th>}<th>Product</th><th>Seller</th><th>Category / price</th>
                <th>{pending ? 'Submitted' : 'Reviewed by / on'}</th><th>Actions</th></tr>}
        </thead><tbody>{rows.map(row => view === 'sellers'
          ? <tr key={row.id}><td><strong>{row.name}</strong><small>Seller #{row.id} · {row.email}</small></td><td>{row.pending}</td>
            <td>{dateTime(row.oldest)}</td><td><button onClick={() => navigate('products', row)}>Review products</button></td></tr>
          : view === 'history' ? <tr key={row.id}><td><strong>{row.product_name}</strong><small>#{row.product_id} · Version {row.revision}</small></td>
            <td>{row.seller_name}<small>Seller #{row.seller_id}</small></td><td><Status value={row.decision} /></td>
            <td>{row.admin_name || 'Not recorded'}{row.admin_id && <small>Admin #{row.admin_id}</small>}</td><td>{dateTime(row.reviewed_at)}</td>
            <td><button onClick={() => setDetail({ type: 'history', id: row.id })}>View record</button></td></tr>
            : <tr key={row.id}>
              {pending && <td><input type="checkbox" aria-label={`Select ${row.name}`} checked={selection.some(p => p.id === row.id)}
                onChange={e => setSelection(e.target.checked ? [...selection, row] : selection.filter(p => p.id !== row.id))} /></td>}
              <td><div className="review-product-cell">{row.image_url && <img src={getProductImageUrl(row.image_url)} alt="" loading="lazy" />}
                <div><strong>{row.name}</strong><small>#{row.id} · Version {row.revision}{!row.is_active && ' · Inactive'}</small></div></div></td>
              <td>{row.seller.name}<small>Seller #{row.seller.id}</small></td><td>{row.category}<small>{money(row.price)}</small></td>
              <td>{pending ? dateTime(row.submitted_at) : <>{row.reviewed_by || 'Not recorded'}<small>{dateTime(row.reviewed_at)}</small></>}</td>
              <td><div className="review-row-actions"><button onClick={() => setDetail({ type: 'product', id: row.id })}>{pending ? 'Review' : 'Details'}</button>
                <button onClick={() => navigate('history', null, row)}>History</button></div></td>
            </tr>)}</tbody></table>}
    </div>
    <footer className="review-pagination"><label>Rows per page<select value={limit} onChange={e => { setLimit(Number(e.target.value)); setPages([null]); setSelection([]) }}>
      <option value={25}>25</option><option value={50}>50</option></select></label><span>Page {pages.length}</span>
      <button disabled={loading || pages.length === 1} onClick={() => { setPages(pages.slice(0, -1)); setSelection([]) }}>Previous</button>
      <button disabled={loading || !data.next_cursor} onClick={() => { setPages([...pages, data.next_cursor]); setSelection([]) }}>Next</button></footer>
    {detail && <ReviewPanel key={`${detail.type}-${detail.id || 'bulk'}`} detail={detail} onClose={() => setDetail(null)}
      onReviewed={reviewed} onHistory={p => navigate('history', null, p)} onRefresh={refresh} />}
  </div>
}

function Status({ value }) { return <span className={`product-status status-${value}`}>{value}</span> }

function ReviewPanel({ detail, onClose, onReviewed, onHistory, onRefresh }) {
  const dialog = useRef(null)
  const [record, setRecord] = useState(null)
  const [error, setError] = useState('')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [stale, setStale] = useState(false)
  const bulk = detail.type === 'bulk'
  const history = detail.type === 'history'
  useEffect(() => {
    dialog.current.showModal()
    const controller = new AbortController()
    if (!bulk) {
      const request = history ? getReviewDetails(detail.id, controller.signal) : getProductReview(detail.id, controller.signal)
      request.then(data => { if (!controller.signal.aborted) setRecord(data.review || data.product) })
        .catch(err => { if (!controller.signal.aborted) setError(err.message) })
    }
    return () => controller.abort()
  }, [bulk, history, detail.id])
  async function decide(status, next = false) {
    if (status === 'rejected' && !notes.trim()) { setError('Enter a rejection reason for the seller.'); return }
    setSaving(true); setError('')
    try {
      if (bulk) await reviewSelectedProducts({ status, notes, items: detail.items.map(p => ({ product_id: p.id, expected_revision: p.revision })) })
      else await updateProductApproval(record.id, { status, notes, expected_revision: record.revision })
      onReviewed(bulk ? detail.items.length : 1, next)
    } catch (err) { setError(err.message); setStale(true); onRefresh() }
    finally { setSaving(false) }
  }
  const p = history ? record?.snapshot : record
  const reviewable = bulk || (!history && p?.approval_status === 'pending' && p?.is_active)
  return <dialog className="review-panel" ref={dialog} aria-labelledby="review-panel-title" onCancel={e => {
    if (saving) e.preventDefault(); else onClose()
  }} onClose={onClose}>
    <header><h2 id="review-panel-title">{bulk ? `Review ${detail.items.length} selected products` : history ? 'Review record' : 'Product review'}</h2>
      <button autoFocus disabled={saving} onClick={onClose} aria-label="Close review panel">Close</button></header>
    {error && <p className="error-message" role="alert">{error}</p>}
    {stale && <p>Close this panel and reopen the products to check their latest state before trying again.</p>}
    {bulk ? <><p>This decision and note apply to every product below. Each receives its own history entry.</p>
      <ul>{detail.items.map(item => <li key={item.id}>{item.name} · #{item.id} · {item.seller.name} · Version {item.revision}</li>)}</ul></>
      : !record ? <p>Loading details…</p> : <>
        {history && record.provenance === 'legacy_current' && <p className="review-notice">Legacy record: the reviewer, review date, and original reviewed details were not recorded. These product details were captured when history tracking was introduced.</p>}
        {p.image_url && <img className="review-detail-image" src={getProductImageUrl(p.image_url)} alt={p.name} />}
        <h3>{p.name}</h3><p className="review-description">{p.description || 'No description supplied.'}</p>
        <dl className="review-facts"><dt>Product / version</dt><dd>#{p.id} / {p.revision}</dd>
          <dt>Category</dt><dd>{p.category} · #{p.category_id}</dd><dt>Price</dt><dd>{money(p.price)}</dd>
          <dt>Seller</dt><dd>{p.seller.name} · #{p.seller.id}<br />{p.seller.email}</dd>
          <dt>Submitted</dt><dd>{dateTime(p.submitted_at)}</dd><dt>Active at capture</dt><dd>{p.is_active ? 'Yes' : 'No'}</dd>
          <dt>{history ? 'Decision' : 'Current status'}</dt><dd><Status value={history ? record.decision : p.approval_status} /></dd>
          {history ? <><dt>Previous status</dt><dd>{record.previous_status || 'Not recorded'}</dd>
            <dt>Reviewed by</dt><dd>{record.admin_name || 'Not recorded'}{record.admin_id && ` · Admin #${record.admin_id}`}</dd>
            <dt>Reviewed on</dt><dd>{dateTime(record.reviewed_at)}</dd><dt>Record created</dt><dd>{dateTime(record.recorded_at)}</dd>
            <dt>Reason / notes</dt><dd className="review-description">{record.notes || 'Not recorded'}</dd><dt>Record ID</dt><dd>#{record.id}</dd></>
            : <><dt>Reviewed by</dt><dd>{p.reviewed_by || 'Not recorded'}</dd><dt>Reviewed on</dt><dd>{dateTime(p.reviewed_at)}</dd>
              <dt>Reason / notes</dt><dd>{p.notes || 'None'}</dd></>}
        </dl><button disabled={saving} onClick={() => onHistory({ id: p.id, name: p.name })}>View complete product history</button>
      </>}
    {reviewable && <section className="review-decision">
      <label>Reason / notes (required for rejection)<textarea value={notes} maxLength={2000} rows={4}
        disabled={saving || stale} onChange={e => setNotes(e.target.value)} /></label>
      <small>Notes are visible to the seller and other administrators.</small>
      <div className="review-row-actions"><button className="approve-button" disabled={saving || stale} onClick={() => decide('approved')}>{saving ? 'Saving…' : bulk ? 'Approve selected' : 'Approve'}</button>
        {!bulk && <button disabled={saving || stale} onClick={() => decide('approved', true)}>Approve & review next</button>}
        <button className="reject-button" disabled={saving || stale} onClick={() => decide('rejected')}>{bulk ? 'Reject selected' : 'Reject'}</button>
      </div></section>}
  </dialog>
}
