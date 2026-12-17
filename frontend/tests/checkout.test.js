import test from 'node:test'
import assert from 'node:assert/strict'
import { loadCheckout } from '../src/services/checkout.js'

const order = {
  order_id: 7, status: 'payment_pending', total_amount: 39.98,
  items: [{ product_id: 3, price_at_purchase: 19.99, quantity: 2, subtotal: 39.98 }],
}
const api = { getCustomerAddresses: async () => [], getMyOrders: async () => ({ orders: [order] }) }

test('retry restores the original order without reading the current cart', async () => {
  const { cart, pendingOrder } = await loadCheckout('7', api)
  assert.equal(cart.items[0].price, 19.99)
  assert.equal(cart.total, 39.98)
  assert.equal(pendingOrder.orderId, 7)
})

test('normal checkout loads only the current cart', async () => {
  const cart = { items: [], total: 0 }
  assert.deepEqual(await loadCheckout(null, { getCart: async () => cart, getCustomerAddresses: async () => [] }),
    { cart, pendingOrder: null, addresses: [], address: undefined })
})

test('unknown and already paid orders cannot fall back to a new checkout', async () => {
  await assert.rejects(loadCheckout('9', api), /not found/)
  await assert.rejects(loadCheckout('7', {
    getMyOrders: async () => ({ orders: [{ ...order, status: 'confirmed' }] }),
  }), /no longer waiting/)
})

test('retry keeps the shipping snapshot without loading saved addresses', async () => {
  const shipping = { city: 'Mumbai' }
  const result = await loadCheckout('7', {
    getMyOrders: async () => ({ orders: [{ ...order, shipping_address: shipping }] }),
  })
  assert.deepEqual(result.address, shipping)
  assert.deepEqual(result.pendingOrder.shippingAddress, shipping)
})

test('older unpaid orders offer the default address for confirmation', async () => {
  const result = await loadCheckout('7', {
    ...api, getCustomerAddresses: async () => [{ id: 1 }, { id: 2, is_default: true }],
  })
  assert.equal(result.address.id, 2)
  assert.equal(result.pendingOrder.shippingAddress, undefined)
})
