const ORDER_STAGES = ['placed', 'confirmed', 'shipped', 'delivered']

export default function OrderProgress({ status, audience = 'customer' }) {
  if (status === 'payment_pending') {
    return <div className="order-progress-message"><span aria-hidden="true">◷</span><span>{audience === 'seller' ? 'Payment is pending. Waiting for customer payment before fulfillment.' : 'Payment is pending. Complete payment to start processing this order.'}</span></div>
  }
  if (status === 'cancelled') {
    return <div className="order-progress-message order-progress-cancelled"><span aria-hidden="true">×</span><span>This order was cancelled.</span></div>
  }
  const currentIndex = ORDER_STAGES.indexOf(status)
  if (currentIndex < 0) return null
  return (
    <ol className="order-progress" aria-label={`Order progress: ${status}`}>
      {ORDER_STAGES.map((stage, index) => (
        <li aria-current={index === currentIndex ? 'step' : undefined} className={index <= currentIndex ? 'is-complete' : ''} key={stage}>
          <span className="order-progress-dot" aria-hidden="true">{index < currentIndex ? '✓' : index + 1}</span>
          <span>{stage}</span>
        </li>
      ))}
    </ol>
  )
}

