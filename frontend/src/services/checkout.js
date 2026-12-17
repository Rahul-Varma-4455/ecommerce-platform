// A payment retry must use the original purchase prices, even if the cart changed.
export async function loadCheckout(retryId, { getCart, getMyOrders }) {
  if (retryId === null) {
    return { cart: await getCart(), pendingOrder: null }
  }

  const { orders } = await getMyOrders()
  const order = orders.find(item => item.order_id === Number(retryId))
  if (!order) throw new Error('Order not found')
  if (order.status !== 'payment_pending') {
    throw new Error('This order is no longer waiting for payment.')
  }

  return {
    cart: {
      items: order.items.map(item => ({ ...item, price: item.price_at_purchase })),
      total: order.total_amount,
    },
    pendingOrder: { orderId: order.order_id, totalAmount: order.total_amount },
  }
}
