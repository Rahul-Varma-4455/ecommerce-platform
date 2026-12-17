import { useEffect, useState } from 'react'

import { Link, useNavigate, useSearchParams, } from 'react-router-dom'
import {
  getCart,
  getMyOrders,
  getCustomerAddresses,
  placeOrder,
  updatePendingOrderShippingAddress,
  createPayment,
  verifyPayment,
  cancelPayment,
} from '../services/api'

function Checkout() {
  const [cart, setCart] = useState(null)
  const [loading, setLoading] = useState(true)
  const [placingOrder, setPlacingOrder] = useState(false)
  const [error, setError] = useState('')
  const [pendingOrder, setPendingOrder] = useState(null)
  const [addresses, setAddresses] = useState([])
  const [selectedAddressId, setSelectedAddressId] = useState('new')
  const [saveAddress, setSaveAddress] = useState(false)
  const [addressForm, setAddressForm] = useState({
    label: 'Home', recipient_name: '', phone: '', address_line1: '', address_line2: '',
    city: '', state: '', postal_code: '', country: 'India',
  })

  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const retryOrderId = searchParams.get('retry')

  async function loadCart() {
  setLoading(true)
  setError('')

  try {
    // Existing unpaid order retry
    if (retryOrderId) {
      const data = await getMyOrders()

      const existingOrder = data.orders.find(
        (order) =>
          order.order_id === Number(retryOrderId)
      )

      if (!existingOrder) {
        throw new Error(
          'Order not found'
        )
      }

      if (
        existingOrder.status !==
        'payment_pending'
      ) {
        throw new Error(
          'This order is no longer waiting for payment.'
        )
      }

      setCart({
        items: existingOrder.items.map(
          (item) => ({
            product_id: item.product_id,
            product_name: item.product_name,
            quantity: item.quantity,
            price: item.price_at_purchase,
            subtotal: item.subtotal,
          })
        ),
        total: existingOrder.total_amount,
      })

      setPendingOrder({
        orderId: existingOrder.order_id,
        totalAmount: existingOrder.total_amount,
        shippingAddress: existingOrder.shipping_address,
      })
      if (existingOrder.shipping_address) {
        setAddressForm(existingOrder.shipping_address)
      } else {
        const savedAddresses = await getCustomerAddresses()
        setAddresses(savedAddresses)
        const defaultAddress = savedAddresses.find((address) => address.is_default) || savedAddresses[0]
        if (defaultAddress) {
          setSelectedAddressId(String(defaultAddress.id))
          setAddressForm(defaultAddress)
        }
      }

      return
    }

    // Normal checkout flow
    const [data, savedAddresses] = await Promise.all([getCart(), getCustomerAddresses()])
    setCart(data)
    setAddresses(savedAddresses)
    const defaultAddress = savedAddresses.find((address) => address.is_default) || savedAddresses[0]
    if (defaultAddress) {
      setSelectedAddressId(String(defaultAddress.id))
      setAddressForm(defaultAddress)
    } else {
      setSelectedAddressId('new')
    }

  } catch (error) {
    setError(error.message)
  } finally {
    setLoading(false)
  }
}



  useEffect(() => {
    loadCart()
  }, [retryOrderId])

  function handleAddressChange(event) {
    const { name, value } = event.target
    setAddressForm((current) => ({ ...current, [name]: value }))
  }

  function getShippingAddress() {
    const savedAddress = addresses.find((address) => String(address.id) === selectedAddressId)
    return savedAddress || {
      ...addressForm,
      recipient_name: addressForm.recipient_name.trim(),
      phone: addressForm.phone.trim(),
      address_line1: addressForm.address_line1.trim(),
      address_line2: addressForm.address_line2.trim() || null,
      city: addressForm.city.trim(),
      state: addressForm.state.trim(),
      postal_code: addressForm.postal_code.trim(),
      country: addressForm.country.trim(),
    }
  }

  function validateShippingAddress(shippingAddress) {
    const requiredFields = ['recipient_name', 'phone', 'address_line1', 'city', 'state', 'postal_code', 'country']
    if (requiredFields.some((field) => !shippingAddress[field])) {
      throw new Error('Please complete all required delivery address fields.')
    }
  }

  async function handlePlaceOrder() {
  setPlacingOrder(true)
  setError('')

  try {
    let orderId
    let totalAmount

    // Create a new ShopSphere order only if
    // there is no existing unpaid order.
    if (!pendingOrder) {
      const shippingAddress = getShippingAddress()
      validateShippingAddress(shippingAddress)
      const savedAddress = addresses.some((address) => String(address.id) === selectedAddressId)
      const expectedTotalPaise = cart.items.reduce(
        (total, item) => total + Math.round(Number(item.price) * 100) * item.quantity,
        0
      )
      const orderData = await placeOrder(
        shippingAddress,
        !savedAddress && saveAddress,
        expectedTotalPaise
      )

      orderId = orderData.order.id
      totalAmount = orderData.order.total_amount

      setPendingOrder({
        orderId,
        totalAmount,
        shippingAddress: pendingOrder?.shippingAddress || addressForm,
      })
    } else {
      // Retry payment for the existing order.
      orderId = pendingOrder.orderId
      totalAmount = pendingOrder.totalAmount
      if (!pendingOrder.shippingAddress) {
        const shippingAddress = getShippingAddress()
        validateShippingAddress(shippingAddress)
        const savedAddress = addresses.some((address) => String(address.id) === selectedAddressId)
        await updatePendingOrderShippingAddress(orderId, shippingAddress, !savedAddress && saveAddress)
        setPendingOrder({ ...pendingOrder, shippingAddress })
      }
    }

    // Create or retrieve the Razorpay payment order.
    const paymentData = await createPayment(orderId)

    if (!window.Razorpay) {
      throw new Error(
        'Razorpay Checkout failed to load. Please refresh the page and try again.'
      )
    }

    const options = {
      key: paymentData.razorpay.key_id,

      amount: paymentData.razorpay.amount,

      currency: paymentData.razorpay.currency,

      name: 'ShopSphere',

      description: `Payment for Order #${orderId}`,

      order_id: paymentData.razorpay.order_id,

      handler: async function (response) {
        try {
          setError('')

          const verificationData = await verifyPayment({
            orderId,
            razorpayOrderId:
              response.razorpay_order_id,
            razorpayPaymentId:
              response.razorpay_payment_id,
            razorpaySignature:
              response.razorpay_signature,
          })

          navigate('/order-success', {
            state: {
              orderId:
                verificationData.order.id,

              totalAmount:
                verificationData.order.total_amount,

              paymentStatus:
                verificationData.payment.status,
            },
          })
        } catch (error) {
          setError(
            error.message ||
              'Payment verification failed.'
          )

          setPlacingOrder(false)
        }
      },

      prefill: {
        name: '',
        email: '',
      },

      theme: {
        color: '#2563eb',
      },

      modal: {
        ondismiss: async function () {
          try {
            await cancelPayment(orderId)

            setError(
              'Payment was cancelled. You can retry the payment for this order.'
            )
          } catch (error) {
            setError(error.message)
          } finally {
            setPlacingOrder(false)
          }
        },
      },
    }

    const razorpay = new window.Razorpay(options)

    razorpay.on(
      'payment.failed',
      async function (response) {
        console.error(
          'Razorpay payment failed:',
          response.error
        )

        setError(
          response.error?.description ||
            'Payment failed. You can retry the payment.'
        )

        setPlacingOrder(false)
      }
    )

    razorpay.open()

  } catch (error) {
    setError(error.message)
    setPlacingOrder(false)
  }
}

  if (loading) {
    return (
      <div className="checkout-page">
        <h1>Checkout</h1>
        <p>Loading order summary...</p>
      </div>
    )
  }

  if (error && !cart) {
    return (
      <div className="checkout-page">
        <h1>Checkout</h1>

        <p className="error-message">
          {error}
        </p>

        <Link
          to="/cart"
          className="primary-button"
        >
          Back to Cart
        </Link>
      </div>
    )
  }

  if (!cart || cart.items.length === 0) {
    return (
      <div className="checkout-page">
        <h1>Checkout</h1>

        <div className="cart-empty">
          <h2>Your cart is empty</h2>

          <p>
            Add products before proceeding to checkout.
          </p>

          <Link
            to="/products"
            className="primary-button"
          >
            Continue Shopping
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="checkout-page">

      <div className="checkout-header">
        <h1>Checkout</h1>

        <p>
          Review your order before placing it.
        </p>
      </div>

      {error && (
        <p className="error-message">
          {error}
        </p>
      )}

      <div className="checkout-layout">

        <div className="checkout-items">

          {pendingOrder?.shippingAddress ? (
            <section className="checkout-address-card">
              <span className="customer-eyebrow">DELIVERING TO</span>
              {pendingOrder.shippingAddress ? (
                <p><strong>{pendingOrder.shippingAddress.recipient_name}</strong><br />{pendingOrder.shippingAddress.address_line1}{pendingOrder.shippingAddress.address_line2 ? `, ${pendingOrder.shippingAddress.address_line2}` : ''}<br />{pendingOrder.shippingAddress.city}, {pendingOrder.shippingAddress.state} {pendingOrder.shippingAddress.postal_code}<br />{pendingOrder.shippingAddress.country}<br />{pendingOrder.shippingAddress.phone}</p>
              ) : <p>Address details were not saved on this older order.</p>}
            </section>
          ) : (
            <section className="checkout-address-form">
              <div className="checkout-address-heading"><span className="customer-eyebrow">DELIVERY DETAILS</span><h2>Where should we send it?</h2></div>
              {addresses.length > 0 && (
                <label className="checkout-address-select">Saved address
                  <select value={selectedAddressId} onChange={(event) => {
                    setSelectedAddressId(event.target.value)
                    const selected = addresses.find((address) => String(address.id) === event.target.value)
                    if (selected) setAddressForm(selected)
                  }}>
                    {addresses.map((address) => <option key={address.id} value={address.id}>{address.label} · {address.address_line1}, {address.city}</option>)}
                    <option value="new">Enter a new address</option>
                  </select>
                </label>
              )}
              {selectedAddressId === 'new' ? (
                <div className="checkout-address-fields">
                  <label>Recipient name<input name="recipient_name" autoComplete="name" value={addressForm.recipient_name || ''} onChange={handleAddressChange} required /></label>
                  <label>Phone<input name="phone" type="tel" autoComplete="tel" value={addressForm.phone || ''} onChange={handleAddressChange} required /></label>
                  <label className="checkout-field-wide">Address line 1<input name="address_line1" autoComplete="address-line1" value={addressForm.address_line1 || ''} onChange={handleAddressChange} required /></label>
                  <label className="checkout-field-wide">Address line 2 <span>(optional)</span><input name="address_line2" autoComplete="address-line2" value={addressForm.address_line2 || ''} onChange={handleAddressChange} /></label>
                  <label>City<input name="city" autoComplete="address-level2" value={addressForm.city || ''} onChange={handleAddressChange} required /></label>
                  <label>State<input name="state" autoComplete="address-level1" value={addressForm.state || ''} onChange={handleAddressChange} required /></label>
                  <label>Postal code<input name="postal_code" autoComplete="postal-code" value={addressForm.postal_code || ''} onChange={handleAddressChange} required /></label>
                  <label>Country<input name="country" autoComplete="country-name" value={addressForm.country || ''} onChange={handleAddressChange} required /></label>
                  <label className="checkout-save-address"><input type="checkbox" checked={saveAddress} onChange={(event) => setSaveAddress(event.target.checked)} /> Save this address for next time</label>
                </div>
              ) : (
                <div className="checkout-address-card"><strong>{addressForm.recipient_name}</strong><p>{addressForm.address_line1}{addressForm.address_line2 ? `, ${addressForm.address_line2}` : ''}<br />{addressForm.city}, {addressForm.state} {addressForm.postal_code}<br />{addressForm.country} · {addressForm.phone}</p></div>
              )}
            </section>
          )}

          <h2>Order Items</h2>

          {cart.items.map((item) => (
            <div
              className="checkout-item"
              key={item.product_id}
            >
              <div>
                <h3>{item.product_name}</h3>

                <p>
                  ₹
                  {item.price.toLocaleString(
                    'en-IN'
                  )}

                  {' × '}

                  {item.quantity}
                </p>
              </div>

              <strong>
                ₹
                {item.subtotal.toLocaleString(
                  'en-IN'
                )}
              </strong>
            </div>
          ))}

        </div>

        <div className="checkout-summary">

          <h2>Order Summary</h2>

          <div className="checkout-summary-row">
            <span>Items</span>

            <span>
              {cart.items.length}
            </span>
          </div>

          <div className="checkout-summary-row checkout-total">
            <span>Total</span>

            <span>
              ₹
              {cart.total.toLocaleString(
                'en-IN'
              )}
            </span>
          </div>

          <button
            className="primary-button checkout-place-button"
            onClick={handlePlaceOrder}
            disabled={placingOrder}
          >
            {placingOrder
              ? 'Opening Payment...'
               : pendingOrder
               ? 'Retry Payment'
               : 'Pay Now'}
          </button>

          <Link
            to="/cart"
            className="secondary-button checkout-back-button"
          >
            Back to Cart
          </Link>

        </div>

      </div>

    </div>
  )
}

export default Checkout
