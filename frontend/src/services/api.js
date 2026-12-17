const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export async function registerUser(name, email, password) {
  const response = await fetch(`${API_BASE_URL}/users`, {
    method: 'POST',

    headers: {
      'Content-Type': 'application/json',
    },

    body: JSON.stringify({
      name,
      email,
      password,
    }),
  })

  const data = await response.json()

  if (!response.ok) {
    const message = Array.isArray(data.detail)
      ? data.detail.map(error => error.msg).join(', ')
      : data.detail

    throw new Error(message || 'Registration failed')
  }

  return data
}


export function getProductImageUrl(imageUrl) {
  if (!imageUrl) return ''
  return imageUrl.startsWith('http') ? imageUrl : `${API_BASE_URL}${imageUrl}`
}

export async function loginUser(email, password) {
  const response = await fetch(`${API_BASE_URL}/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      email,
      password,
    }),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Login failed')
  }

  return data
}

export async function getCurrentUser() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/me`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to get user information')
  }

  return data
}

export async function updateCurrentUser(profile) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/me`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(profile),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to update your profile')
  localStorage.setItem('user', JSON.stringify(data))
  window.dispatchEvent(new Event('shopsphere:profile-updated'))
  return data
}

export async function getCustomerAddresses() {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/customer/addresses`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to load your addresses')
  return data.addresses || []
}

export async function createCustomerAddress(address) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/customer/addresses`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(address),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to save this address')
  return data
}

export async function setDefaultCustomerAddress(addressId) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/customer/addresses/${addressId}/default`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to update the default address')
  return data
}

export async function deleteCustomerAddress(addressId) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/customer/addresses/${addressId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to remove this address')
  return data
}

export async function getMySupportTickets() {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/support/tickets`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to load support requests')
  return data.tickets || []
}

export async function createSupportTicket(ticket) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/support/tickets`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(ticket),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to send support request')
  return data
}

export async function getAdminSupportTickets() {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/admin/support/tickets`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to load support requests')
  return data.tickets || []
}

export async function updateAdminSupportTicket(ticketId, status) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/admin/support/tickets/${ticketId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ status }),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to update support request')
  return data
}
export async function getProducts({
  search = '',
  categoryId = '',
  minPrice = '',
  maxPrice = '',
  sortBy = 'newest',
  page = 1,
} = {}) {

  const params = new URLSearchParams()

  params.append('skip', String(Math.max(0, page - 1) * 20))
  params.append('limit', '20')
  params.append('sort_by', sortBy)

  if (search.trim()) {
    params.append('search', search.trim())
  }

  if (categoryId) {
    params.append('category_id', categoryId)
  }

  if (minPrice !== '') {
    params.append('min_price', minPrice)
  }

  if (maxPrice !== '') {
    params.append('max_price', maxPrice)
  }

  const response = await fetch(
    `${API_BASE_URL}/products?${params.toString()}`
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load products')
  }

  return data
}

export async function getProductDetails(productId) {
  const response = await fetch(`${API_BASE_URL}/products/${productId}`)
  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load product')
  }

  return data
}

export async function getCategories() {
  const response = await fetch(`${API_BASE_URL}/categories`)

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load categories')
  }

  return data
}

export async function addToCart(productId, quantity = 1) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/cart/items`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      product_id: productId,
      quantity: quantity,
    }),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to add product to cart')
  }

  window.dispatchEvent(new Event('shopsphere:cart-updated'))

  return data
}

export async function getCart() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/cart`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load cart')
  }

  return data
}
export async function removeFromCart(productId) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/cart/items/${productId}`,
    {
      method: 'DELETE',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to remove product from cart')
  }

  window.dispatchEvent(new Event('shopsphere:cart-updated'))

  return data
}
export async function updateCartItem(productId, quantity) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/cart/items/${productId}`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        quantity: quantity,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to update cart quantity')
  }

  window.dispatchEvent(new Event('shopsphere:cart-updated'))

  return data
}

export async function placeOrder(shippingAddress, saveAddress = false, expectedTotalPaise) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/orders`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      shipping_address: shippingAddress,
      save_address: saveAddress,
      expected_total_paise: expectedTotalPaise,
    }),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to place order')
  }

  return data
}

export async function updatePendingOrderShippingAddress(orderId, shippingAddress, saveAddress = false) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/orders/${orderId}/shipping-address`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ shipping_address: shippingAddress, save_address: saveAddress }),
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to update the delivery address')
  return data
}
export async function getMyOrders() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/orders`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load orders')
  }

  return data
}


export async function getSellerProducts() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/seller/products`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load seller products')
  }

  return data
}

export async function createProduct(productData) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/products`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(productData),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to create product')
  }

  return data
}

export async function uploadProductImage(productId, imageFile) {
  const token = localStorage.getItem('access_token')
  const formData = new FormData()
  formData.append('image', imageFile)

  const response = await fetch(
    `${API_BASE_URL}/seller/products/${productId}/image`,
    {
      method: 'PUT',
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    }
  )
  const data = await response.json()
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to upload product image')
  }
  return data
}

export async function deleteProductImage(productId) {
  const token = localStorage.getItem('access_token')
  const response = await fetch(
    `${API_BASE_URL}/seller/products/${productId}/image`,
    {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    }
  )
  const data = await response.json()
  if (!response.ok) {
    throw new Error(data.detail || 'Failed to remove product image')
  }
  return data
}

export async function updateSellerProduct(productId, productData) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/seller/products/${productId}`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(productData),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to update product')
  }

  return data
}

export async function deleteSellerProduct(productId) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/seller/products/${productId}`,
    {
      method: 'DELETE',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to deactivate product')
  }

  return data
}

export async function getSellerInventory() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/seller/inventory`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to load inventory'
    )
  }

  return data
}

export async function updateInventory(
  productId,
  quantity,
  reorderLevel
) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/inventory/${productId}`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        quantity: quantity,
        reorder_level: reorderLevel,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to update inventory'
    )
  }

  return data
}

export async function getLowStockProducts() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/seller/inventory/low-stock`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to load low-stock products'
    )
  }

  return data
}

export async function getSellerOrders() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_BASE_URL}/seller/orders`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to load seller orders'
    )
  }

  return data
}

export async function updateSellerOrderStatus(
  orderId,
  status
) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/seller/orders/${orderId}`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        status: status,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to update order status'
    )
  }

  return data
 }

async function reviewRequest(path, { params = {}, method = 'GET', body, signal } = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) query.set(key, value)
  })
  const response = await fetch(`${API_BASE_URL}${path}?${query}`, {
    method, signal,
    headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}`, 'Content-Type': 'application/json' },
    ...(body ? { body: JSON.stringify(body) } : {}),
  })
  const data = await response.json()
  if (!response.ok) {
    const message = Array.isArray(data.detail) ? data.detail.map(item => item.msg).join(', ') : data.detail
    throw new Error(message || 'The review request failed. Please retry.')
  }
  return data
}

export const getAdminProducts = (params, signal) => reviewRequest('/admin/products', { params, signal })
export const getReviewSellers = (params, signal) => reviewRequest('/admin/reviews/sellers', { params, signal })
export const getReviewHistory = (params, signal) => reviewRequest('/admin/reviews/history', { params, signal })
export const getReviewDetails = (id, signal) => reviewRequest(`/admin/reviews/history/${id}`, { signal })
export const getProductReview = (id, signal) => reviewRequest(`/admin/products/${id}/review`, { signal })
export const updateProductApproval = (id, body) => reviewRequest(`/admin/products/${id}/approval`, { method: 'PUT', body })
export const reviewSelectedProducts = (body) => reviewRequest('/admin/reviews/bulk', { method: 'POST', body })

export async function getAdminUsers() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/admin/users`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to load users')
  }

  return data
}

export async function updateUserRole(userId, role) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/admin/users/${userId}/role`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        role: role,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || 'Failed to update user role')
  }

  return data
}

export async function updateUserStatus(userId, isActive) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/admin/users/${userId}/status`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        is_active: isActive,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to update user status'
    )
  }

  return data
}

export async function getAdminDashboardAnalytics() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/admin/dashboard`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to load admin analytics'
    )
  }

  return data
}

export async function getAdminOrders() {
  const token = localStorage.getItem('access_token')
  const response = await fetch(`${API_BASE_URL}/admin/orders?limit=50`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || 'Failed to load platform orders')
  return data
}

export async function getAdminRevenueAnalytics() {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/admin/analytics/revenue`,
    {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to load revenue analytics'
    )
  }

  return data
}

export async function createPayment(orderId) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/payments/create`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        order_id: orderId,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to create payment'
    )
  }

  return data
}


export async function verifyPayment({
  orderId,
  razorpayOrderId,
  razorpayPaymentId,
  razorpaySignature,
}) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/payments/verify`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        order_id: orderId,
        razorpay_order_id: razorpayOrderId,
        razorpay_payment_id: razorpayPaymentId,
        razorpay_signature: razorpaySignature,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Payment verification failed'
    )
  }

  return data
}

export async function cancelPayment(orderId) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/payments/cancel`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        order_id: orderId,
      }),
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to cancel payment'
    )
  }

  return data
}

export async function cancelMyOrder(orderId) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/orders/${orderId}/cancel`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to cancel order'
    )
  }

  return data
}


export async function cancelSellerOrder(orderId) {
  const token = localStorage.getItem('access_token')

  const response = await fetch(
    `${API_BASE_URL}/seller/orders/${orderId}/cancel`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  )

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.detail || 'Failed to cancel order'
    )
  }

  return data
}
