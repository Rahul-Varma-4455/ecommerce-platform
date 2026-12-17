from pydantic import BaseModel, EmailStr, Field
from typing import Literal


# --------------------------------------------------
# USER SCHEMAS
# --------------------------------------------------

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = None


class CustomerAddressCreate(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=40)
    recipient_name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    address_line1: str = Field(min_length=3, max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=3, max_length=20)
    country: str = Field(default="India", min_length=2, max_length=100)
    is_default: bool = False


class CheckoutCreate(BaseModel):
    shipping_address: CustomerAddressCreate
    save_address: bool = False
    expected_total_paise: int = Field(gt=0)


class CheckoutShippingAddressUpdate(BaseModel):
    shipping_address: CustomerAddressCreate
    save_address: bool = False


class SupportTicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=150)
    message: str = Field(min_length=10, max_length=3000)


class SupportTicketStatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved"]


# --------------------------------------------------
# PRODUCT SCHEMAS
# --------------------------------------------------

class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(
        default=None,
        max_length=1000
    )
    price: float = Field(gt=0)
    category_id: int = Field(gt=0)


# --------------------------------------------------
# INVENTORY SCHEMAS
# --------------------------------------------------

class InventoryCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=0)
    reorder_level: int = Field(ge=0)


class InventoryUpdate(BaseModel):
    quantity: int = Field(ge=0)
    reorder_level: int = Field(ge=0)

# --------------------------------------------------
# CART SCHEMAS
# --------------------------------------------------

class CartItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


# --------------------------------------------------
# ORDER SCHEMAS
# --------------------------------------------------

class OrderStatusUpdate(BaseModel):
    status: str = Field(
        min_length=2,
        max_length=30
    )

# --------------------------------------------------
# ADMIN USER MANAGEMENT SCHEMAS
# --------------------------------------------------

class UserRoleUpdate(BaseModel):
    role: str = Field(
        min_length=1,
        max_length=20
    )

# --------------------------------------------------
# PRODUCT APPROVAL SCHEMA
# --------------------------------------------------

class ProductApprovalUpdate(BaseModel):
    status: Literal["approved", "rejected"]
    expected_revision: int = Field(gt=0)
    notes: str = Field(default="", max_length=2000)


class ReviewSelection(BaseModel):
    product_id: int = Field(gt=0)
    expected_revision: int = Field(gt=0)


class BulkProductReview(BaseModel):
    status: Literal["approved", "rejected"]
    notes: str = Field(default="", max_length=2000)
    items: list[ReviewSelection] = Field(min_length=1, max_length=50)

class ProductUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    price: float = Field(gt=0)
    category_id: int = Field(gt=0)

class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)

class UserStatusUpdate(BaseModel):
    is_active: bool    

class PaymentCreate(BaseModel):
    order_id: int = Field(gt=0)

class PaymentVerify(BaseModel):
    order_id: int = Field(gt=0)
    razorpay_order_id: str = Field(min_length=1)
    razorpay_payment_id: str = Field(min_length=1)
    razorpay_signature: str = Field(min_length=1)

class PaymentCancel(BaseModel):
    order_id: int = Field(gt=0)
