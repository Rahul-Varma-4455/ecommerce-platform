import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  createProduct,
  deleteProductImage,
  getCategories,
  getSellerProducts,
  getProductImageUrl,
  uploadProductImage,
  updateSellerProduct,
} from '../services/api'

function SellerProductForm() {
  const { productId } = useParams()
  return <ProductEditor key={productId ?? 'new'} productId={productId} />
}

function ProductEditor({ productId }) {
  const navigate = useNavigate()

  const isEditMode = Boolean(productId)

  const [categories, setCategories] = useState([])

  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [price, setPrice] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [imageUrl, setImageUrl] = useState('')
  const [imageFile, setImageFile] = useState(null)
  const [imagePreview, setImagePreview] = useState('')
  const [removeImage, setRemoveImage] = useState(false)

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function loadForm() {
      try {
        const [categories, products] = await Promise.all([
          getCategories(),
          productId ? getSellerProducts() : null,
        ])
        if (!active) return
        setCategories(categories)
        if (productId) {
          const product = products.find(item => item.id === Number(productId))
          if (!product) throw new Error('Product not found')
          setName(product.name)
          setDescription(product.description || '')
          setPrice(product.price)
          setCategoryId(String(product.category_id))
          setImageUrl(product.image_url || '')
        }
      } catch (error) {
        if (active) setError(error.message)
      } finally {
        if (active) setLoading(false)
      }
    }
    loadForm()
    return () => { active = false }
  }, [productId])

  useEffect(() => {
    if (imagePreview) return () => URL.revokeObjectURL(imagePreview)
  }, [imagePreview])

  function selectImage(file) {
    setImageFile(file)
    setImagePreview(file ? URL.createObjectURL(file) : '')
  }

  async function handleSubmit(event) {
    event.preventDefault()

    setSaving(true)
    setError('')

    try {
      const productData = {
        name: name.trim(),
        description: description.trim() || null,
        price: Number(price),
        category_id: Number(categoryId),
      }

      let savedProductId = Number(productId)
      if (isEditMode) {
        await updateSellerProduct(
          savedProductId,
          productData
        )
      } else {
        const response = await createProduct(productData)
        savedProductId = response.product.id
      }

      try {
        if (imageFile) {
          await uploadProductImage(savedProductId, imageFile)
        } else if (isEditMode && removeImage && imageUrl) {
          await deleteProductImage(savedProductId)
        }
      } catch (imageError) {
        if (!isEditMode) {
          navigate('/seller/products', {
            state: {
              imageUploadError: `Product created, but its image was not saved: ${imageError.message} Edit the product to try again.`,
            },
          })
          return
        }
        throw imageError
      }

      navigate('/seller/products')
    } catch (error) {
      setError(error.message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="seller-form-page">
        <p>Loading...</p>
      </div>
    )
  }

  return (
    <div className="seller-form-page">

      <div className="seller-form-card">

        <div className="seller-form-header">
          <div>
            <h1>
              {isEditMode
                ? 'Edit Product'
                : 'Add Product'}
            </h1>

            <p>
              {isEditMode
                ? 'Update your product information.'
                : 'Create a new product to sell.'}
            </p>
          </div>

          <Link
            to="/seller/products"
            className="secondary-button"
          >
            Back
          </Link>
        </div>

        {error && (
          <p className="error-message">
            {error}
          </p>
        )}

        <form
          className="seller-product-form"
          onSubmit={handleSubmit}
        >

          <div className="form-group">
            <label htmlFor="product-name">
              Product Name
            </label>

            <input
              id="product-name"
              type="text"
              value={name}
              onChange={(event) =>
                setName(event.target.value)
              }
              placeholder="Enter product name"
              minLength="2"
              maxLength="200"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="product-description">
              Description
            </label>

            <textarea
              id="product-description"
              value={description}
              onChange={(event) =>
                setDescription(event.target.value)
              }
              placeholder="Describe your product"
              maxLength="1000"
              rows="5"
            />
          </div>

          <div className="form-group">
            <label htmlFor="product-price">
              Price
            </label>

            <input
              id="product-price"
              type="number"
              value={price}
              onChange={(event) =>
                setPrice(event.target.value)
              }
              placeholder="Enter price"
              min="0.01"
              step="0.01"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="product-category">
              Category
            </label>

            <select
              id="product-category"
              value={categoryId}
              onChange={(event) =>
                setCategoryId(event.target.value)
              }
              required
            >
              <option value="">
                Select a category
              </option>

              {categories.map((category) => (
                <option
                  key={category.id}
                  value={category.id}
                >
                  {category.name}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group product-image-field">
            <label htmlFor="product-image">Product image</label>
            <p className="image-field-hint">Add a clear photo so customers can see your product. JPEG, PNG, GIF, or WebP · up to 5 MB.</p>
            {(imagePreview || (imageUrl && !removeImage)) && (
              <div className="product-image-preview">
                <img
                  src={imagePreview || getProductImageUrl(imageUrl)}
                  alt="Product preview"
                />
                <button
                  type="button"
                  className="image-remove-button"
                  onClick={() => {
                    if (imageFile) {
                      selectImage(null)
                    } else {
                      setRemoveImage(true)
                    }
                  }}
                >
                  Remove image
                </button>
              </div>
            )}
            <label className="image-upload-control" htmlFor="product-image">
              <span className="image-upload-icon" aria-hidden="true">＋</span>
              <span>{imageFile ? 'Choose a different image' : imageUrl && !removeImage ? 'Replace image' : 'Choose an image'}</span>
              <input
                id="product-image"
                type="file"
                accept="image/jpeg,image/png,image/gif,image/webp"
                onChange={(event) => {
                  const nextFile = event.target.files?.[0] || null
                  selectImage(nextFile)
                  if (nextFile) setRemoveImage(false)
                  event.target.value = ''
                }}
              />
            </label>
          </div>

          <div className="seller-form-actions">

            <Link
              to="/seller/products"
              className="secondary-button"
            >
              Cancel
            </Link>

            <button
              type="submit"
              className="primary-button"
              disabled={saving}
            >
              {saving
                ? 'Saving...'
                : isEditMode
                  ? 'Update Product'
                  : 'Create Product'}
            </button>

          </div>

        </form>

      </div>

    </div>
  )
}

export default SellerProductForm
