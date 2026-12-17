import jwt
import os
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, status, Depends,Query,UploadFile,File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select,func

from backend.money import to_paise
from backend.auth import create_access_token, decode_access_token
from backend.database import SessionLocal
from backend.models import User, CustomerAddress, SupportTicket, Product, Category, Inventory, Cart, CartItem, Order, OrderFulfillment, OrderItem, Payment
from backend.schemas import UserCreate, UserLogin, UserProfileUpdate, CustomerAddressCreate, CheckoutCreate, CheckoutShippingAddressUpdate, SupportTicketCreate, SupportTicketStatusUpdate, ProductCreate,InventoryCreate,InventoryUpdate,CartItemCreate,OrderStatusUpdate,UserRoleUpdate,ProductApprovalUpdate,ProductUpdate,ProductCreate,CartItemUpdate,UserStatusUpdate,PaymentCreate,PaymentVerify,PaymentCancel
from backend.security import hash_password, verify_password
from backend.payment_service import razorpay_client
from backend.product_reviews import build_review_router, resubmit
from backend.models import ProductReviewVersion, ProductReviewDecision

app = FastAPI()

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
PRODUCT_IMAGE_DIR = UPLOAD_DIR / "products"
PRODUCT_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
MAX_PRODUCT_IMAGE_BYTES = 5 * 1024 * 1024
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


def product_image_extension(contents: bytes, content_type: str | None) -> str:
    image_signatures = {
        "image/jpeg": (".jpg", contents.startswith(b"\xff\xd8\xff")),
        "image/png": (".png", contents.startswith(b"\x89PNG\r\n\x1a\n")),
        "image/gif": (".gif", contents.startswith((b"GIF87a", b"GIF89a"))),
        "image/webp": (
            ".webp",
            len(contents) >= 12 and contents[:4] == b"RIFF" and contents[8:12] == b"WEBP",
        ),
    }
    image_format = image_signatures.get(content_type or "")
    if not image_format or not image_format[1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a valid JPEG, PNG, GIF, or WebP image.",
        )
    return image_format[0]


def remove_product_image(image_url: str | None) -> None:
    if not image_url or not image_url.startswith("/uploads/products/"):
        return
    with SessionLocal() as session:
        if session.scalar(select(ProductReviewVersion.id).where(ProductReviewVersion.image_url == image_url).limit(1)):
            return
    filename = Path(image_url).name
    image_path = PRODUCT_IMAGE_DIR / filename
    if image_path.parent == PRODUCT_IMAGE_DIR:
        image_path.unlink(missing_ok=True)


def aggregate_order_status(current_status: str, fulfillments: list[OrderFulfillment]) -> str:
    if current_status in {"payment_pending", "cancelled"}:
        return current_status

    statuses = [fulfillment.status for fulfillment in fulfillments]
    active_statuses = [status for status in statuses if status != "cancelled"]
    if not active_statuses:
        return "cancelled" if statuses else current_status
    if "payment_pending" in active_statuses:
        return "payment_pending"
    if "placed" in active_statuses:
        return "placed"
    if all(status == "delivered" for status in active_statuses):
        return "delivered"
    if all(status in {"shipped", "delivered"} for status in active_statuses):
        return "shipped"
    return "confirmed"

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["http://localhost:5173"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173"
]

frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")

if frontend_url:
    allowed_origins.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()

# --------------------------------------------------
# GET CURRENT LOGGED-IN USER
# --------------------------------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    token = credentials.credentials

    try:
        payload = decode_access_token(token)

    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user_id = payload.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    with SessionLocal() as session:

     user = session.scalar(
        select(User).where(User.id == int(user_id))
    )

    if not user:
       raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="User not found"
       )

    if not user.is_active:
       raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="User account is inactive"
       )

    return user   

# --------------------------------------------------
# ROLE-BASED ACCESS CONTROL
# --------------------------------------------------

def require_role(required_role: str):

    def role_checker(
        current_user: User = Depends(get_current_user)
    ):

        if current_user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource",
            )

        return current_user

    return role_checker


# --------------------------------------------------
# HOME / HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "E-Commerce API is running!"
    }


# --------------------------------------------------
# GET ALL USERS
# --------------------------------------------------

# @app.get("/users")
# def get_users():
@app.get("/users")
def get_users(
    current_user: User = Depends(require_role("admin"))
 ):

    with SessionLocal() as session:

        users = session.scalars(
            select(User)
        ).all()

        return [
            {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
            }
            for user in users
        ]


# --------------------------------------------------
# REGISTER / CREATE USER
# --------------------------------------------------

@app.post("/users")
def create_user(user_data: UserCreate):

    with SessionLocal() as session:

        # Check if email already exists
        existing_user = session.scalar(
            select(User).where(
                User.email == user_data.email
            )
        )

        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered",
            )

        # Hash password
        hashed_password = hash_password(
            user_data.password
        )

        # Create new user
        new_user = User(
            name=user_data.name,
            email=user_data.email,
            password_hash=hashed_password,
            role="customer",
        )

        # Add user to database
        session.add(new_user)

        # Save changes
        session.commit()

        # Get generated ID
        session.refresh(new_user)

        return {
            "message": "User created successfully",
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email,
            "role": new_user.role,
        }


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.post("/login")
def login(user_data: UserLogin):

    with SessionLocal() as session:

        # Find user by email
        user = session.scalar(
            select(User).where(
                User.email == user_data.email
            )
        )

        # User does not exist
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        # Verify password
        if not verify_password(
            user_data.password,
            user.password_hash
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        # Create JWT token
        access_token = create_access_token(
            user.id,
            user.role
        )

        return {
            "access_token": access_token,
            "token_type": "bearer",
        }


# --------------------------------------------------
# PROTECTED PROFILE ENDPOINT
# --------------------------------------------------

@app.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):

    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
    }


@app.patch("/me")
def update_my_profile(
    profile_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        user = session.get(User, current_user.id)
        if "name" in profile_data.model_fields_set and profile_data.name:
            user.name = profile_data.name.strip()
        if "email" in profile_data.model_fields_set and profile_data.email:
            existing = session.scalar(
                select(User).where(User.email == profile_data.email, User.id != user.id)
            )
            if existing:
                raise HTTPException(status_code=409, detail="That email is already in use")
            user.email = profile_data.email
        session.commit()
        session.refresh(user)
        return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


def address_to_dict(address: CustomerAddress) -> dict:
    return {
        "id": address.id,
        "label": address.label,
        "recipient_name": address.recipient_name,
        "phone": address.phone,
        "address_line1": address.address_line1,
        "address_line2": address.address_line2,
        "city": address.city,
        "state": address.state,
        "postal_code": address.postal_code,
        "country": address.country,
        "is_default": address.is_default,
    }


@app.get("/customer/addresses")
def get_customer_addresses(
    current_user: User = Depends(require_role("customer")),
):
    with SessionLocal() as session:
        addresses = session.scalars(
            select(CustomerAddress)
            .where(CustomerAddress.user_id == current_user.id)
            .order_by(CustomerAddress.is_default.desc(), CustomerAddress.id.desc())
        ).all()
        return {"addresses": [address_to_dict(address) for address in addresses]}


@app.post("/customer/addresses")
def create_customer_address(
    address_data: CustomerAddressCreate,
    current_user: User = Depends(require_role("customer")),
):
    with SessionLocal() as session:
        has_addresses = session.scalar(
            select(func.count()).select_from(CustomerAddress)
            .where(CustomerAddress.user_id == current_user.id)
        ) or 0
        if address_data.is_default or not has_addresses:
            session.query(CustomerAddress).filter(
                CustomerAddress.user_id == current_user.id
            ).update({CustomerAddress.is_default: False})
        address = CustomerAddress(
            user_id=current_user.id,
            **address_data.model_dump(exclude={"is_default"}),
            is_default=address_data.is_default or not has_addresses,
        )
        session.add(address)
        session.commit()
        session.refresh(address)
        return address_to_dict(address)


@app.post("/customer/addresses/{address_id}/default")
def set_default_customer_address(
    address_id: int,
    current_user: User = Depends(require_role("customer")),
):
    with SessionLocal() as session:
        address = session.scalar(
            select(CustomerAddress).where(
                CustomerAddress.id == address_id,
                CustomerAddress.user_id == current_user.id,
            )
        )
        if not address:
            raise HTTPException(status_code=404, detail="Address not found")
        session.query(CustomerAddress).filter(
            CustomerAddress.user_id == current_user.id
        ).update({CustomerAddress.is_default: False})
        address.is_default = True
        session.commit()
        session.refresh(address)
        return address_to_dict(address)


@app.delete("/customer/addresses/{address_id}")
def delete_customer_address(
    address_id: int,
    current_user: User = Depends(require_role("customer")),
):
    with SessionLocal() as session:
        address = session.scalar(
            select(CustomerAddress).where(
                CustomerAddress.id == address_id,
                CustomerAddress.user_id == current_user.id,
            )
        )
        if not address:
            raise HTTPException(status_code=404, detail="Address not found")
        was_default = address.is_default
        session.delete(address)
        session.flush()
        if was_default:
            replacement = session.scalar(
                select(CustomerAddress).where(
                    CustomerAddress.user_id == current_user.id
                ).order_by(CustomerAddress.id.desc())
            )
            if replacement:
                replacement.is_default = True
        session.commit()
        return {"message": "Address removed"}


def support_ticket_to_dict(ticket: SupportTicket, customer: User | None = None) -> dict:
    result = {
        "id": ticket.id,
        "subject": ticket.subject,
        "message": ticket.message,
        "status": ticket.status,
        "created_at": ticket.created_at,
    }
    if customer:
        result.update({"customer_name": customer.name, "customer_email": customer.email})
    return result


@app.post("/support/tickets")
def create_support_ticket(
    ticket_data: SupportTicketCreate,
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        ticket = SupportTicket(
            user_id=current_user.id,
            subject=ticket_data.subject.strip(),
            message=ticket_data.message.strip(),
        )
        session.add(ticket)
        session.commit()
        session.refresh(ticket)
        return support_ticket_to_dict(ticket)


@app.get("/support/tickets")
def get_my_support_tickets(
    current_user: User = Depends(get_current_user),
):
    with SessionLocal() as session:
        tickets = session.scalars(
            select(SupportTicket)
            .where(SupportTicket.user_id == current_user.id)
            .order_by(SupportTicket.id.desc())
        ).all()
        return {"tickets": [support_ticket_to_dict(ticket) for ticket in tickets]}


@app.get("/admin/support/tickets")
def get_admin_support_tickets(
    current_user: User = Depends(require_role("admin")),
):
    with SessionLocal() as session:
        tickets = session.scalars(
            select(SupportTicket).order_by(SupportTicket.id.desc()).limit(100)
        ).all()
        result = []
        for ticket in tickets:
            customer = session.get(User, ticket.user_id)
            result.append(support_ticket_to_dict(ticket, customer))
        return {"tickets": result}


@app.patch("/admin/support/tickets/{ticket_id}")
def update_support_ticket_status(
    ticket_id: int,
    status_data: SupportTicketStatusUpdate,
    current_user: User = Depends(require_role("admin")),
):
    with SessionLocal() as session:
        ticket = session.get(SupportTicket, ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail="Support request not found")
        ticket.status = status_data.status
        session.commit()
        session.refresh(ticket)
        customer = session.get(User, ticket.user_id)
        return support_ticket_to_dict(ticket, customer)


# --------------------------------------------------
# CUSTOMER-ONLY ENDPOINT
# --------------------------------------------------

@app.get("/customer/dashboard")
def customer_dashboard(
    current_user: User = Depends(
        require_role("customer")
    )
):

    return {
        "message": "Welcome to the customer dashboard!",
        "user": current_user.name,
        "role": current_user.role,
    }

@app.post("/payments/create")
def create_payment(
    payment_data: PaymentCreate,
    current_user: User = Depends(require_role("customer"))
):
    with SessionLocal() as session:

        order = session.scalar(
            select(Order).where(
                Order.id == payment_data.order_id,
                Order.user_id == current_user.id
            ).with_for_update()
        )

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        if order.status != "payment_pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This order is no longer awaiting payment.",
            )

        existing_payment = session.scalar(
            select(Payment).where(
                Payment.order_id == order.id
            ).with_for_update()
        )

        if existing_payment:
            if existing_payment.status == "success":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Order has already been paid"
                )

            return {
                "message": "Payment already exists",
                "payment": {
                    "id": existing_payment.id,
                    "order_id": order.id,
                    "gateway_order_id": existing_payment.gateway_order_id,
                    "amount": float(existing_payment.amount),
                    "status": existing_payment.status,
                    "payment_gateway": existing_payment.payment_gateway
                },
                "razorpay": {
                    "key_id": os.getenv("RAZORPAY_KEY_ID"),
                    "order_id": existing_payment.gateway_order_id,
                    "amount": to_paise(existing_payment.amount),
                    "currency": "INR"
                }
            }

        amount_in_paise = to_paise(order.total_amount)

        razorpay_order = razorpay_client.order.create({
            "amount": amount_in_paise,
            "currency": "INR",
            "receipt": f"shopsphere_order_{order.id}",
        })

        payment = Payment(
            order_id=order.id,
            payment_gateway="razorpay",
            gateway_order_id=razorpay_order["id"],
            amount=order.total_amount,
            status="created"
        )

        session.add(payment)
        session.commit()
        session.refresh(payment)

        return {
            "message": "Payment created successfully",
            "payment": {
                "id": payment.id,
                "order_id": order.id,
                "gateway_order_id": payment.gateway_order_id,
                "amount": float(payment.amount),
                "status": payment.status,
                "payment_gateway": payment.payment_gateway
            },
            "razorpay": {
                "key_id": os.getenv("RAZORPAY_KEY_ID"),
                "order_id": razorpay_order["id"],
                "amount": amount_in_paise,
                "currency": "INR"
            }
        }

@app.post("/payments/verify")
def verify_payment(
    payment_data: PaymentVerify,
    current_user: User = Depends(require_role("customer"))
):
    with SessionLocal() as session:

        # Find the customer's order
        order = session.scalar(
            select(Order).where(
                Order.id == payment_data.order_id,
                Order.user_id == current_user.id
            ).with_for_update()
        )

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        # Find the payment record
        payment = session.scalar(
            select(Payment).where(
                Payment.order_id == order.id
            ).with_for_update()
        )

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment record not found"
            )

        # Prevent paying an already successful order again
        if payment.status == "success":
            return {
                "message": "Payment already verified",
                "order": {
                    "id": order.id,
                    "status": order.status,
                    "total_amount": float(order.total_amount),
                },
                "payment": {
                    "id": payment.id,
                    "order_id": order.id,
                    "status": payment.status,
                    "gateway_payment_id": payment.gateway_payment_id
                }
            }

        if order.status != "payment_pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This order is no longer awaiting payment.",
            )

        # Verify that the Razorpay order ID matches our database
        if payment.gateway_order_id != payment_data.razorpay_order_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Razorpay order ID does not match"
            )

        try:
            razorpay_client.utility.verify_payment_signature({
                "razorpay_order_id": payment_data.razorpay_order_id,
                "razorpay_payment_id": payment_data.razorpay_payment_id,
                "razorpay_signature": payment_data.razorpay_signature,
            })

        except Exception:
            payment.status = "failed"

            session.commit()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment verification failed"
            )

        # A valid checkout signature proves the callback is authentic, but
        # fulfillment must wait until Razorpay confirms the captured payment.
        expected_amount_paise = to_paise(order.total_amount)
        if to_paise(payment.amount) != expected_amount_paise:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The payment amount does not match the order.",
            )

        try:
            gateway_payment = razorpay_client.payment.fetch(
                payment_data.razorpay_payment_id
            )

            if gateway_payment.get("id") != payment_data.razorpay_payment_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Razorpay returned a different payment.",
                )

            if gateway_payment.get("order_id") != payment.gateway_order_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="The payment does not belong to this Razorpay order.",
                )

            if (
                gateway_payment.get("amount") != expected_amount_paise
                or gateway_payment.get("currency") != "INR"
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="The payment amount or currency does not match the order.",
                )

            if gateway_payment.get("status") == "authorized":
                gateway_payment = razorpay_client.payment.capture(
                    payment_data.razorpay_payment_id,
                    expected_amount_paise,
                    {"currency": "INR"},
                )

            if (
                gateway_payment.get("id") != payment_data.razorpay_payment_id
                or gateway_payment.get("order_id") != payment.gateway_order_id
                or gateway_payment.get("amount") != expected_amount_paise
                or gateway_payment.get("currency") != "INR"
                or gateway_payment.get("status") != "captured"
                or gateway_payment.get("captured") is not True
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "Razorpay has not confirmed a captured payment "
                        "for the full order amount."
                    ),
                )

        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=(
                    "Razorpay could not confirm the payment status. "
                    "Retry verification shortly."
                ),
            )

        # Persist success only after Razorpay confirms the exact captured amount.
        fulfillments = session.scalars(
            select(OrderFulfillment)
            .where(OrderFulfillment.order_id == order.id)
            .with_for_update()
        ).all()
        if not fulfillments:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No seller fulfillment is associated with this order.",
            )
        for fulfillment in fulfillments:
            if fulfillment.status == "payment_pending":
                fulfillment.status = "confirmed"

        payment.gateway_payment_id = (
            payment_data.razorpay_payment_id
        )

        payment.status = "success"

        # Mark the ShopSphere order as confirmed
        order.status = aggregate_order_status("confirmed", fulfillments)

        session.commit()

        session.refresh(payment)
        session.refresh(order)

        return {
            "message": "Payment verified successfully",
            "payment": {
                "id": payment.id,
                "order_id": order.id,
                "gateway_order_id": payment.gateway_order_id,
                "gateway_payment_id": payment.gateway_payment_id,
                "amount": float(payment.amount),
                "status": payment.status,
                "payment_gateway": payment.payment_gateway
            },
            "order": {
                "id": order.id,
                "status": order.status,
                "total_amount": float(order.total_amount)
            }
        }

@app.post("/payments/cancel")
def cancel_payment(
    payment_data: PaymentCancel,
    current_user: User = Depends(require_role("customer"))
):
    with SessionLocal() as session:

        order = session.scalar(
            select(Order).where(
                Order.id == payment_data.order_id,
                Order.user_id == current_user.id
            ).with_for_update()
        )

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        if order.status != "payment_pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This order is no longer awaiting payment.",
            )

        payment = session.scalar(
            select(Payment).where(
                Payment.order_id == order.id
            ).with_for_update()
        )

        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment record not found"
            )

        if payment.status == "success":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Successful payment cannot be cancelled"
            )

        payment.status = "cancelled"

        order.status = "payment_pending"

        session.commit()
        session.refresh(payment)

        return {
            "message": "Payment marked as cancelled",
            "payment": {
                "id": payment.id,
                "order_id": payment.order_id,
                "status": payment.status
            },
            "order": {
               "id": order.id,
                "status": order.status
            }

        }
    
# --------------------------------------------------
# SELLER-ONLY ENDPOINT
# --------------------------------------------------

@app.get("/seller/dashboard")
def seller_dashboard(
    current_user: User = Depends(
        require_role("seller")
    )
):

    return {
        "message": "Welcome to the seller dashboard!",
        "user": current_user.name,
        "role": current_user.role,
    }

# --------------------------------------------------
# CREATE PRODUCT - SELLER ONLY
# --------------------------------------------------

@app.post("/products")
def create_product(
    product_data: ProductCreate,
    current_user: User = Depends(require_role("seller"))
):
    with SessionLocal() as session:
        category = session.get(Category, product_data.category_id)

        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found"
            )

        new_product = Product(
            name=product_data.name,
            description=product_data.description,
            price=product_data.price,
            category_id=product_data.category_id,
            seller_id=current_user.id,
            approval_status="pending",
            is_active=True
        )

        session.add(new_product)
        session.flush()

        new_inventory = Inventory(
            product_id=new_product.id,
            quantity=0,
            reorder_level=5
        )

        session.add(new_inventory)

        session.commit()
        session.refresh(new_product)

        return {
            "message": "Product created successfully",
            "product": {
                "id": new_product.id,
                "name": new_product.name,
                "description": new_product.description,
                "price": float(new_product.price),
                "category_id": new_product.category_id,
                "image_url": new_product.image_url,
                "seller_id": new_product.seller_id,
                "approval_status": new_product.approval_status,
                "is_active": new_product.is_active,
                "inventory": {
                    "quantity": new_inventory.quantity,
                    "reorder_level": new_inventory.reorder_level
                }
            }
        }

# --------------------------------------------------
# GET PRODUCTS WITH SEARCH & FILTERING
# --------------------------------------------------

@app.put("/seller/products/{product_id}/image")
async def upload_seller_product_image(
    product_id: int,
    image: UploadFile = File(...),
    current_user: User = Depends(require_role("seller")),
):
    contents = await image.read(MAX_PRODUCT_IMAGE_BYTES + 1)
    await image.close()
    if len(contents) > MAX_PRODUCT_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Product images must be 5 MB or smaller.",
        )
    extension = product_image_extension(contents, image.content_type)

    with SessionLocal() as session:
        product = session.scalar(select(Product).where(Product.id == product_id).with_for_update())
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )
        if product.seller_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own products",
            )

        filename = f"{uuid4().hex}{extension}"
        image_path = PRODUCT_IMAGE_DIR / filename
        old_image_url = product.image_url
        image_path.write_bytes(contents)
        product.image_url = f"/uploads/products/{filename}"
        resubmit(product)
        try:
            session.commit()
            session.refresh(product)
        except Exception:
            session.rollback()
            image_path.unlink(missing_ok=True)
            raise

        remove_product_image(old_image_url)
        return {"message": "Product image uploaded successfully", "image_url": product.image_url}


@app.delete("/seller/products/{product_id}/image")
def delete_seller_product_image(
    product_id: int,
    current_user: User = Depends(require_role("seller")),
):
    with SessionLocal() as session:
        product = session.scalar(select(Product).where(Product.id == product_id).with_for_update())
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )
        if product.seller_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own products",
            )
        old_image_url = product.image_url
        product.image_url = None
        resubmit(product)
        session.commit()
        remove_product_image(old_image_url)
        return {"message": "Product image removed successfully"}


@app.get("/products")
def get_products(
    search: str | None = None,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|name)$"),
   skip: int = Query(
        default=0,
        ge=0
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100
    ),
):

    with SessionLocal() as session:

        query = select(Product).where(
            Product.approval_status == "approved",
            Product.is_active == True
    )

        # Search across the product name and description.
        if search:
            query = query.where(
                Product.name.ilike(f"%{search}%")
                | Product.description.ilike(f"%{search}%")
            )

        # Filter by category
        if category_id:
            query = query.where(
                Product.category_id == category_id
            )

        # Minimum price
        if min_price is not None:
            query = query.where(
                Product.price >= min_price
            )

        # Maximum price
        if max_price is not None:
            query = query.where(
                Product.price <= max_price
            )

        total = session.scalar(
            select(func.count()).select_from(query.order_by(None).subquery())
        ) or 0

        sort_columns = {
            "newest": Product.created_at.desc(),
            "price_asc": Product.price.asc(),
            "price_desc": Product.price.desc(),
            "name": Product.name.asc(),
        }
        products = session.scalars(
            query.order_by(sort_columns[sort_by], Product.id.desc())
            .offset(skip)
            .limit(limit)
        ).all()

        return {
            "products": [
            {
                "id": product.id,
                "name": product.name,
                "description": product.description,
                "price": float(product.price),
                "category_id": product.category_id,
                "seller_id": product.seller_id,
                "approval_status": product.approval_status,
                "created_at": product.created_at,
                "updated_at": product.updated_at,
                "is_active": product.is_active,
                "image_url": product.image_url,
            }
            for product in products
            ],
            "total": total,
            "skip": skip,
            "limit": limit,
            "has_next": skip + len(products) < total,
        }


@app.get("/products/{product_id}")
def get_product_details(product_id: int):
    with SessionLocal() as session:
        product = session.scalar(
            select(Product).where(
                Product.id == product_id,
                Product.approval_status == "approved",
                Product.is_active == True,
            )
        )
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )

        category = session.get(Category, product.category_id)
        seller = session.get(User, product.seller_id)
        inventory = session.scalar(
            select(Inventory).where(Inventory.product_id == product.id)
        )
        return {
            "id": product.id,
            "name": product.name,
            "description": product.description,
            "price": float(product.price),
            "category_id": product.category_id,
            "category_name": category.name if category else "",
            "seller_name": seller.name if seller else "ShopSphere seller",
            "stock_quantity": inventory.quantity if inventory else 0,
            "image_url": product.image_url,
        }

# --------------------------------------------------
# GET ALL CATEGORIES
# --------------------------------------------------

@app.get("/categories")
def get_categories():

    with SessionLocal() as session:

        categories = session.scalars(
            select(Category)
        ).all()

        return [
            {
                "id": category.id,
                "name": category.name,
                "description": category.description,
            }
            for category in categories
        ]


# --------------------------------------------------
# CREATE INVENTORY - SELLER ONLY
# --------------------------------------------------

@app.post("/inventory")
def create_inventory(
    inventory_data: InventoryCreate,
    current_user: User = Depends(
        require_role("seller")
    )
):

    with SessionLocal() as session:

        # Find the product
        product = session.get(
            Product,
            inventory_data.product_id
        )

        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )

        # Make sure the product belongs to this seller
        if product.seller_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only manage your own products",
            )

        # Check whether inventory already exists
        existing_inventory = session.scalar(
            select(Inventory).where(
                Inventory.product_id
                == inventory_data.product_id
            )
        )

        if existing_inventory:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Inventory already exists for this product",
            )

        # Create inventory
        new_inventory = Inventory(
            product_id=inventory_data.product_id,
            quantity=inventory_data.quantity,
            reorder_level=inventory_data.reorder_level,
        )

        session.add(new_inventory)
        session.commit()
        session.refresh(new_inventory)

        return {
            "message": "Inventory created successfully",
            "inventory": {
                "id": new_inventory.id,
                "product_id": new_inventory.product_id,
                "quantity": new_inventory.quantity,
                "reorder_level": new_inventory.reorder_level,
            },
        }

# --------------------------------------------------
# GET SELLER INVENTORY
# --------------------------------------------------

@app.get("/seller/inventory")
def get_seller_inventory(
    current_user: User = Depends(
        require_role("seller")
    )
):

    with SessionLocal() as session:

        products = session.scalars(
            select(Product).where(
                Product.seller_id == current_user.id
            )
        ).all()

        result = []

        for product in products:

            inventory = session.scalar(
                select(Inventory).where(
                    Inventory.product_id == product.id
                )
            )

            result.append(
                {
                    "product_id": product.id,
                    "product_name": product.name,
                    "image_url": product.image_url,
                    "price": float(product.price),
                    "quantity": (
                        inventory.quantity
                        if inventory
                        else 0
                    ),
                    "reorder_level": (
                        inventory.reorder_level
                        if inventory
                        else 0
                    ),
                }
            )

        return result


# --------------------------------------------------
# UPDATE INVENTORY - SELLER ONLY
# --------------------------------------------------

@app.put("/inventory/{product_id}")
def update_inventory(
    product_id: int,
    inventory_data: InventoryUpdate,
    current_user: User = Depends(
        require_role("seller")
    )
):

    with SessionLocal() as session:

        # Find product
        product = session.get(
            Product,
            product_id
        )

        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )

        # Make sure this product belongs to the seller
        if product.seller_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only manage your own products",
            )

        # Find inventory
        inventory = session.scalar(
            select(Inventory).where(
                Inventory.product_id == product_id
            )
        )

        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory not found",
            )

        # Update inventory
        inventory.quantity = inventory_data.quantity
        inventory.reorder_level = inventory_data.reorder_level

        session.commit()
        session.refresh(inventory)

        return {
            "message": "Inventory updated successfully",
            "inventory": {
                "id": inventory.id,
                "product_id": inventory.product_id,
                "quantity": inventory.quantity,
                "reorder_level": inventory.reorder_level,
            },
        }


# --------------------------------------------------
# GET LOW-STOCK PRODUCTS - SELLER ONLY
# --------------------------------------------------

@app.get("/seller/inventory/low-stock")
def get_low_stock_inventory(
    current_user: User = Depends(
        require_role("seller")
    )
):

    with SessionLocal() as session:

        products = session.scalars(
            select(Product).where(
                Product.seller_id == current_user.id
            )
        ).all()

        low_stock_products = []

        for product in products:

            inventory = session.scalar(
                select(Inventory).where(
                    Inventory.product_id == product.id
                )
            )

            if inventory and inventory.quantity <= inventory.reorder_level:

                low_stock_products.append(
                    {
                        "product_id": product.id,
                        "product_name": product.name,
                        "quantity": inventory.quantity,
                        "reorder_level": inventory.reorder_level,
                        "status": "LOW STOCK",
                    }
                )

        return low_stock_products

# --------------------------------------------------
# GET SELLER PRODUCTS
# --------------------------------------------------
@app.get("/seller/products")
def get_seller_products(
    current_user: User = Depends(require_role("seller"))
):
    with SessionLocal() as session:

        products = session.scalars(
            select(Product)
            .where(Product.seller_id == current_user.id)
            .order_by(Product.id)
        ).all()

        decisions = dict(session.execute(
            select(Product.id, ProductReviewDecision.notes)
            .join(ProductReviewVersion, (ProductReviewVersion.product_id == Product.id) &
                  (ProductReviewVersion.revision == Product.review_revision))
            .join(ProductReviewDecision, ProductReviewDecision.version_id == ProductReviewVersion.id)
            .where(Product.seller_id == current_user.id)
        ).all())
        return [
            {
                "id": product.id,
                "name": product.name,
                "description": product.description,
                "price": float(product.price),
                "category_id": product.category_id,
                "image_url": product.image_url,
                "approval_status": product.approval_status,
                "review_notes": decisions.get(product.id),
                "is_active": product.is_active,
                "created_at": product.created_at,
                "updated_at": product.updated_at
            }
            for product in products
        ]

# --------------------------------------------------
# UPDATE SELLER PRODUCTS
# --------------------------------------------------
@app.put("/seller/products/{product_id}")
def update_seller_product(
    product_id: int,
    product_data: ProductUpdate,
    current_user: User = Depends(require_role("seller"))
):
    with SessionLocal() as session:

        product = session.scalar(select(Product).where(Product.id == product_id).with_for_update())

        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )

        # Security check:
        # seller can update only their own product
        if product.seller_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own products"
            )

        # Check that category exists
        category = session.get(Category, product_data.category_id)

        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found"
            )

        product.name = product_data.name
        product.description = product_data.description
        product.price = product_data.price
        product.category_id = product_data.category_id
        # Any seller edit requires admin re-approval
        resubmit(product)

        session.commit()
        session.refresh(product)

        return {
            "message": "Product updated successfully",
            "product": {
                "id": product.id,
                "name": product.name,
                "description": product.description,
                "price": float(product.price),
                "category_id": product.category_id,
                "seller_id": product.seller_id,
                "approval_status": product.approval_status,
                "created_at": product.created_at,
                "updated_at": product.updated_at
            }
        }
    
# --------------------------------------------------
# DELETE SELLER PRODUCTS
# --------------------------------------------------
@app.delete("/seller/products/{product_id}")
def delete_seller_product(
    product_id: int,
    current_user: User = Depends(require_role("seller"))
):
    with SessionLocal() as session:

        product = session.scalar(select(Product).where(Product.id == product_id).with_for_update())

        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )

        # Seller can delete only their own product
        if product.seller_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own products"
            )

        # Already inactive
        if not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Product is already inactive"
            )

        # Soft delete
        product.is_active = False

        session.commit()
        session.refresh(product)

        return {
            "message": "Product deactivated successfully",
            "product": {
                "id": product.id,
                "name": product.name,
                "is_active": product.is_active
            }
        }

# --------------------------------------------------
# ADD PRODUCT TO CART - CUSTOMER ONLY
# --------------------------------------------------

@app.post("/cart/items")
def add_to_cart(
    cart_item_data: CartItemCreate,
    current_user: User = Depends(
        require_role("customer")
    )
):

    with SessionLocal() as session:

        # ------------------------------------------
        # 1. Find the product
        # ------------------------------------------

        product = session.get(
            Product,
            cart_item_data.product_id
        )

        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )

        # ------------------------------------------
        # 2. Find inventory
        # ------------------------------------------

        inventory = session.scalar(
            select(Inventory).where(
                Inventory.product_id
                == cart_item_data.product_id
            )
        )

        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory not found for this product",
            )

        # ------------------------------------------
        # 3. Check available stock
        # ------------------------------------------

        if (
            cart_item_data.quantity
            > inventory.quantity
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Not enough stock available",
            )

        # ------------------------------------------
        # 4. Find customer's cart
        # ------------------------------------------

        cart = session.scalar(
            select(Cart).where(
                Cart.user_id == current_user.id
            )
        )

        # ------------------------------------------
        # 5. Create cart if it doesn't exist
        # ------------------------------------------

        if not cart:

            cart = Cart(
                user_id=current_user.id
            )

            session.add(cart)
            session.flush()

        # ------------------------------------------
        # 6. Check whether product is already
        #    in the cart
        # ------------------------------------------

        existing_item = session.scalar(
            select(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.product_id
                == cart_item_data.product_id,
            )
        )

        # ------------------------------------------
        # 7. Add or increase quantity
        # ------------------------------------------

        if existing_item:

            new_quantity = (
                existing_item.quantity
                + cart_item_data.quantity
            )

            if new_quantity > inventory.quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Not enough stock available",
                )

            existing_item.quantity = new_quantity

            cart_item = existing_item

        else:

            cart_item = CartItem(
                cart_id=cart.id,
                product_id=cart_item_data.product_id,
                quantity=cart_item_data.quantity,
            )

            session.add(cart_item)

        # ------------------------------------------
        # 8. Save
        # ------------------------------------------

        session.commit()
        session.refresh(cart_item)

        return {
            "message": "Product added to cart",
            "cart_item": {
                "id": cart_item.id,
                "cart_id": cart_item.cart_id,
                "product_id": cart_item.product_id,
                "quantity": cart_item.quantity,
            },
        }

# --------------------------------------------------
# GET CUSTOMER CART
# --------------------------------------------------

@app.get("/cart")
def get_cart(
    current_user: User = Depends(
        require_role("customer")
    )
):

    with SessionLocal() as session:

        # Find customer's cart
        cart = session.scalar(
            select(Cart).where(
                Cart.user_id == current_user.id
            )
        )

        # Cart doesn't exist
        if not cart:
            return {
                "cart_id": None,
                "items": [],
                "total": 0
            }

        # Find cart items
        cart_items = session.scalars(
            select(CartItem).where(
                CartItem.cart_id == cart.id
            )
        ).all()

        items = []
        total = 0

        for item in cart_items:

            product = session.get(
                Product,
                item.product_id
            )

            if not product:
                continue

            subtotal = float(product.price) * item.quantity

            items.append(
                {
                    "product_id": product.id,
                    "product_name": product.name,
                    "price": float(product.price),
                    "quantity": item.quantity,
                    "subtotal": subtotal,
                }
            )

            total += subtotal

        return {
            "cart_id": cart.id,
            "items": items,
            "total": total,
        }

@app.delete("/cart/items/{product_id}")
def remove_cart_item(
    product_id: int,
    current_user: User = Depends(require_role("customer"))
):
    with SessionLocal() as session:
        cart = session.scalar(
            select(Cart).where(Cart.user_id == current_user.id)
        )

        if not cart:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart not found"
            )

        cart_item = session.scalar(
            select(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.product_id == product_id
            )
        )

        if not cart_item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found in cart"
            )

        session.delete(cart_item)
        session.commit()

        return {
            "message": "Product removed from cart successfully"
        }

@app.put("/cart/items/{product_id}")
def update_cart_item(
    product_id: int,
    cart_data: CartItemUpdate,
    current_user: User = Depends(require_role("customer"))
):
    with SessionLocal() as session:
        cart = session.scalar(
            select(Cart).where(Cart.user_id == current_user.id)
        )

        if not cart:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart not found"
            )

        cart_item = session.scalar(
            select(CartItem).where(
                CartItem.cart_id == cart.id,
                CartItem.product_id == product_id
            )
        )

        if not cart_item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found in cart"
            )

        inventory = session.scalar(
            select(Inventory).where(
                Inventory.product_id == product_id
            )
        )

        if not inventory:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inventory not found for this product"
            )

        if cart_data.quantity > inventory.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Not enough stock available"
            )

        cart_item.quantity = cart_data.quantity

        session.commit()
        session.refresh(cart_item)

        return {
            "message": "Cart quantity updated successfully",
            "product_id": cart_item.product_id,
            "quantity": cart_item.quantity
        }
# --------------------------------------------------
# PLACE ORDER / CHECKOUT - CUSTOMER ONLY
# --------------------------------------------------

@app.post("/orders")
def place_order(
    checkout_data: CheckoutCreate,
    current_user: User = Depends(
        require_role("customer")
    )
):

    with SessionLocal() as session:

        try:
            # ------------------------------------------
            # 1. Find customer's cart
            # ------------------------------------------

            cart = session.scalar(
                select(Cart).where(
                    Cart.user_id == current_user.id
                )
            )

            if not cart:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cart is empty",
                )

            # ------------------------------------------
            # 2. Get cart items
            # ------------------------------------------

            cart_items = session.scalars(
                select(CartItem).where(
                    CartItem.cart_id == cart.id
                )
            ).all()

            if not cart_items:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cart is empty",
                )

            # ------------------------------------------
            # 3. Check all products and inventory
            #    BEFORE changing anything
            # ------------------------------------------

            order_items_data = []
            total_amount = 0

            for cart_item in cart_items:

                product = session.scalar(
                    select(Product)
                    .where(Product.id == cart_item.product_id)
                    .with_for_update()
                )

                if not product:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=(
                            f"Product {cart_item.product_id} "
                            "not found"
                        ),
                    )

                if not product.is_active or product.approval_status != "approved":
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            "A product in your cart is no longer available. "
                            "Update your cart and try again."
                        ),
                    )

                # Lock inventory row during transaction
                inventory = session.scalar(
                    select(Inventory)
                    .where(
                        Inventory.product_id
                        == product.id
                    )
                    .with_for_update()
                )

                if not inventory:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=(
                            f"Inventory not found for "
                            f"product {product.id}"
                        ),
                    )

                # Check stock
                if cart_item.quantity > inventory.quantity:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Not enough stock for "
                            f"{product.name}"
                        ),
                    )

                # Calculate subtotal
                subtotal = (
                    product.price
                    * cart_item.quantity
                )

                total_amount += subtotal

                order_items_data.append(
                    {
                        "product": product,
                        "inventory": inventory,
                        "quantity": cart_item.quantity,
                        "price": product.price,
                        "subtotal": subtotal,
                    }
                )

            current_total_paise = to_paise(total_amount)
            if current_total_paise != checkout_data.expected_total_paise:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "The cart total changed. Review your cart and "
                        "try again."
                    ),
                )

            # ------------------------------------------
            # 4. Create the order
            # ------------------------------------------

            new_order = Order(
                user_id=current_user.id,
                total_amount=total_amount,
                status="payment_pending",
                shipping_address=checkout_data.shipping_address.model_dump(
                    exclude={"label", "is_default"}
                ),
            )

            session.add(new_order)

            if checkout_data.save_address:
                address_count = session.scalar(
                    select(func.count()).select_from(CustomerAddress)
                    .where(CustomerAddress.user_id == current_user.id)
                ) or 0
                existing_address = session.scalar(
                    select(CustomerAddress).where(
                        CustomerAddress.user_id == current_user.id,
                        CustomerAddress.recipient_name == checkout_data.shipping_address.recipient_name,
                        CustomerAddress.address_line1 == checkout_data.shipping_address.address_line1,
                        CustomerAddress.city == checkout_data.shipping_address.city,
                        CustomerAddress.postal_code == checkout_data.shipping_address.postal_code,
                    )
                )
                if not existing_address:
                    session.add(CustomerAddress(
                        user_id=current_user.id,
                        **checkout_data.shipping_address.model_dump(exclude={"is_default"}),
                        is_default=not address_count,
                    ))

            # Generate order ID
            session.flush()

            seller_fulfillments = {}
            for seller_id in sorted({
                item_data["product"].seller_id
                for item_data in order_items_data
            }):
                fulfillment = OrderFulfillment(
                    order_id=new_order.id,
                    seller_id=seller_id,
                    status="payment_pending",
                )
                session.add(fulfillment)
                seller_fulfillments[seller_id] = fulfillment
            session.flush()

            # ------------------------------------------
            # 5. Create order items
            #    and reduce inventory
            # ------------------------------------------

            for item_data in order_items_data:

                order_item = OrderItem(
                    order_id=new_order.id,
                    fulfillment_id=seller_fulfillments[
                        item_data["product"].seller_id
                    ].id,
                    product_id=item_data["product"].id,
                    quantity=item_data["quantity"],
                    price_at_purchase=item_data["price"],
                    subtotal=item_data["subtotal"],
                )

                session.add(order_item)

                # Reduce inventory
                item_data["inventory"].quantity -= (
                    item_data["quantity"]
                )

            # ------------------------------------------
            # 6. Clear customer's cart
            # ------------------------------------------

            for cart_item in cart_items:
                session.delete(cart_item)

            # ------------------------------------------
            # 7. Commit everything
            # ------------------------------------------

            session.commit()

            return {
                "message": "Order placed successfully",
                "order": {
                    "id": new_order.id,
                    "total_amount": float(
                        new_order.total_amount
                    ),
                    "status": new_order.status,
                },
            }

        except HTTPException:
            session.rollback()
            raise

        except Exception:
            session.rollback()

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to place order",
            )


@app.patch("/orders/{order_id}/shipping-address")
def update_pending_order_shipping_address(
    order_id: int,
    checkout_data: CheckoutShippingAddressUpdate,
    current_user: User = Depends(require_role("customer")),
):
    with SessionLocal() as session:
        order = session.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == current_user.id)
        )
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        if order.status != "payment_pending":
            raise HTTPException(status_code=400, detail="Shipping details can only be updated before payment")
        order.shipping_address = checkout_data.shipping_address.model_dump(
            exclude={"label", "is_default"}
        )
        if checkout_data.save_address:
            exists = session.scalar(
                select(CustomerAddress).where(
                    CustomerAddress.user_id == current_user.id,
                    CustomerAddress.recipient_name == checkout_data.shipping_address.recipient_name,
                    CustomerAddress.address_line1 == checkout_data.shipping_address.address_line1,
                    CustomerAddress.city == checkout_data.shipping_address.city,
                    CustomerAddress.postal_code == checkout_data.shipping_address.postal_code,
                )
            )
            if not exists:
                has_addresses = session.scalar(
                    select(func.count()).select_from(CustomerAddress)
                    .where(CustomerAddress.user_id == current_user.id)
                ) or 0
                session.add(CustomerAddress(
                    user_id=current_user.id,
                    **checkout_data.shipping_address.model_dump(exclude={"is_default"}),
                    is_default=not has_addresses,
                ))
        session.commit()
        return {"message": "Delivery address updated"}

# --------------------------------------------------
# CUSTOMER ORDER HISTORY
# --------------------------------------------------

@app.get("/orders")
def get_my_orders(
    current_user: User = Depends(
        require_role("customer")
    )
):
    with SessionLocal() as session:

        orders = session.scalars(
            select(Order)
            .where(Order.user_id == current_user.id)
            .order_by(Order.id.desc())
        ).all()

        result = []

        for order in orders:

            order_items = session.scalars(
                select(OrderItem)
                .where(
                    OrderItem.order_id == order.id
                )
            ).all()

            payment = session.scalar(
                select(Payment)
                .where(
                    Payment.order_id == order.id
                )
            )

            items = []

            for item in order_items:

                product = session.get(
                    Product,
                    item.product_id
                )
                fulfillment = session.get(
                    OrderFulfillment,
                    item.fulfillment_id,
                )

                items.append({
                    "product_id": item.product_id,
                    "product_name": (
                        product.name
                        if product
                        else "Unknown Product"
                    ),
                    "quantity": item.quantity,
                    "price_at_purchase": float(
                        item.price_at_purchase
                    ),
                    "subtotal": float(
                        item.subtotal
                    ),
                    "fulfillment_status": (
                        fulfillment.status if fulfillment else "unknown"
                    ),
                })

            result.append({
                "order_id": order.id,
                "total_amount": float(
                    order.total_amount
                ),
                "status": order.status,
                "shipping_address": order.shipping_address,
                "payment_status": (
                    payment.status
                    if payment
                    else None
                ),
                "items": items,
            })

        return {
            "orders": result
        }

@app.post("/orders/{order_id}/cancel")
def cancel_my_order(
    order_id: int,
    current_user: User = Depends(
        require_role("customer")
    )
):
    with SessionLocal() as session:

        try:
            order = session.scalar(
                select(Order)
                .where(
                    Order.id == order_id,
                    Order.user_id == current_user.id
                )
                .with_for_update()
            )

            if not order:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Order not found"
                )

            if order.status != "payment_pending":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Only payment-pending orders "
                        "can be cancelled"
                    )
                )

            payment = session.scalar(
                select(Payment).where(
                    Payment.order_id == order.id
                ).with_for_update()
            )

            if payment and payment.status == "success":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A successful payment cannot be cancelled"
                )

            fulfillments = session.scalars(
                select(OrderFulfillment)
                .where(OrderFulfillment.order_id == order.id)
                .order_by(OrderFulfillment.id)
                .with_for_update()
            ).all()

            # Release the inventory reserved by this order.
            order_items = session.scalars(
                select(OrderItem).where(
                    OrderItem.order_id == order.id
                )
            ).all()

            for item in order_items:

                inventory = session.scalar(
                    select(Inventory)
                    .where(
                        Inventory.product_id
                        == item.product_id
                    )
                    .with_for_update()
                )

                if not inventory:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=(
                            f"Inventory not found for "
                            f"product {item.product_id}"
                        )
                    )

                inventory.quantity += item.quantity

            order.status = "cancelled"

            for fulfillment in fulfillments:
                fulfillment.status = "cancelled"

            if payment:
                payment.status = "cancelled"

            session.commit()

            return {
                "message": "Order cancelled successfully",
                "order": {
                    "id": order.id,
                    "status": order.status
                }
            }

        except HTTPException:
            session.rollback()
            raise

        except Exception:
            session.rollback()

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to cancel order"
            )


@app.post("/seller/orders/{order_id}/cancel")
def seller_cancel_order(
    order_id: int,
    current_user: User = Depends(
        require_role("seller")
    )
):
    with SessionLocal() as session:

        try:
            order = session.scalar(
                select(Order)
                .where(Order.id == order_id)
                .with_for_update()
            )

            if not order:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Order not found"
                )

            if order.status != "payment_pending":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Only payment-pending orders "
                        "can be cancelled by a seller"
                    )
                )

            fulfillments = session.scalars(
                select(OrderFulfillment)
                .where(OrderFulfillment.order_id == order.id)
                .order_by(OrderFulfillment.id)
                .with_for_update()
            ).all()
            seller_fulfillment = next(
                (
                    fulfillment
                    for fulfillment in fulfillments
                    if fulfillment.seller_id == current_user.id
                ),
                None,
            )
            if not seller_fulfillment:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        "You do not have permission "
                        "to cancel this order"
                    )
                )

            if len(fulfillments) > 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "A seller cannot cancel a multi-seller order. "
                        "The customer can cancel the unpaid order."
                    ),
                )

            order_items = session.scalars(
                select(OrderItem).where(
                    OrderItem.fulfillment_id == seller_fulfillment.id
                )
            ).all()

            payment = session.scalar(
                select(Payment).where(
                    Payment.order_id == order.id
                ).with_for_update()
            )

            if payment and payment.status == "success":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A successful payment cannot be cancelled"
                )

            # Release reserved inventory.
            for item in order_items:

                inventory = session.scalar(
                    select(Inventory)
                    .where(
                        Inventory.product_id
                        == item.product_id
                    )
                    .with_for_update()
                )

                if not inventory:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=(
                            f"Inventory not found for "
                            f"product {item.product_id}"
                        )
                    )

                inventory.quantity += item.quantity

            order.status = "cancelled"
            seller_fulfillment.status = "cancelled"

            if payment:
                payment.status = "cancelled"

            session.commit()

            return {
                "message": "Order cancelled successfully",
                "order": {
                    "id": order.id,
                    "status": order.status
                }
            }

        except HTTPException:
            session.rollback()
            raise

        except Exception:
            session.rollback()

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to cancel order"
            )

        
# --------------------------------------------------
# SELLER ORDER MANAGEMENT
# --------------------------------------------------

@app.get("/seller/orders")
def get_seller_orders(
    current_user: User = Depends(
        require_role("seller")
    )
):
    with SessionLocal() as session:
        fulfillments = session.scalars(
            select(OrderFulfillment)
            .where(OrderFulfillment.seller_id == current_user.id)
            .order_by(OrderFulfillment.id.desc())
        ).all()
        result = []
        for fulfillment in fulfillments:
            order = session.get(Order, fulfillment.order_id)
            customer = session.get(User, order.user_id) if order else None
            if not order or not customer:
                continue

            fulfillment_count = session.scalar(
                select(func.count())
                .select_from(OrderFulfillment)
                .where(OrderFulfillment.order_id == order.id)
            ) or 0
            can_cancel = (
                order.status == "payment_pending"
                and fulfillment_count == 1
            )
            order_items = session.scalars(
                select(OrderItem)
                .where(OrderItem.fulfillment_id == fulfillment.id)
            ).all()
            for item in order_items:
                product = session.get(Product, item.product_id)
                result.append({
                    "order_id": order.id,
                    "customer": {
                        "id": customer.id,
                        "name": customer.name,
                        "email": customer.email,
                    },
                    "product": {
                        "id": item.product_id,
                        "name": product.name if product else "Unavailable product",
                    },
                    "quantity": item.quantity,
                    "price_at_purchase": float(item.price_at_purchase),
                    "subtotal": float(item.subtotal),
                    "order_status": fulfillment.status,
                    "order_total_status": order.status,
                    "can_cancel": can_cancel,
                    "shipping_address": order.shipping_address,
                })

        return {
            "orders": result
        }

# --------------------------------------------------
# UPDATE SELLER ORDER STATUS
# --------------------------------------------------

@app.put("/seller/orders/{order_id}")
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    current_user: User = Depends(
        require_role("seller")
    )
):
    allowed_statuses = {
        "placed",
        "confirmed",
        "shipped",
        "delivered"
    }

    new_status = status_data.status.lower()

    if new_status not in allowed_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid order status"
        )

    with SessionLocal() as session:
        order = session.scalar(
            select(Order)
            .where(Order.id == order_id)
            .with_for_update()
        )

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        fulfillment = session.scalar(
            select(OrderFulfillment)
            .where(
                OrderFulfillment.order_id == order.id,
                OrderFulfillment.seller_id == current_user.id,
            )
            .with_for_update()
        )
        if not fulfillment:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to update this order"
            )

        payment = session.scalar(
            select(Payment).where(Payment.order_id == order.id)
        )
        if not payment or payment.status != "success":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment must be successful before fulfillment",
            )

        status_flow = {
            "payment_pending": [],
            "placed": ["confirmed"],
            "confirmed": ["shipped"],
            "shipped": ["delivered"],
            "delivered": [],
            "cancelled": [],
        }
        if new_status not in status_flow.get(fulfillment.status, []):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Cannot change fulfillment status "
                    f"from '{fulfillment.status}' to '{new_status}'"
                )
            )

        fulfillment.status = new_status
        fulfillments = session.scalars(
            select(OrderFulfillment).where(
                OrderFulfillment.order_id == order.id
            )
        ).all()
        order.status = aggregate_order_status(order.status, fulfillments)

        session.commit()
        session.refresh(order)
        session.refresh(fulfillment)

        return {
            "message": "Order status updated successfully",
            "order": {
                "id": order.id,
                "status": order.status,
                "fulfillment_status": fulfillment.status,
            }
        }

# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@app.get("/admin/orders")
def get_admin_orders(
    current_user: User = Depends(require_role("admin")),
    limit: int = Query(default=50, ge=1, le=100),
):
    with SessionLocal() as session:
        orders = session.scalars(
            select(Order).order_by(Order.id.desc()).limit(limit)
        ).all()
        result = []
        for order in orders:
            customer = session.get(User, order.user_id)
            payment = session.scalar(
                select(Payment).where(Payment.order_id == order.id)
            )
            order_items = session.scalars(
                select(OrderItem).where(OrderItem.order_id == order.id)
            ).all()
            items = []
            for item in order_items:
                product = session.get(Product, item.product_id)
                fulfillment = session.get(OrderFulfillment, item.fulfillment_id)
                seller = (
                    session.get(User, fulfillment.seller_id)
                    if fulfillment
                    else None
                )
                items.append({
                    "product_name": product.name if product else "Unavailable product",
                    "seller_name": seller.name if seller else "Unknown seller",
                    "fulfillment_status": (
                        fulfillment.status if fulfillment else "unknown"
                    ),
                    "quantity": item.quantity,
                    "subtotal": float(item.subtotal),
                })
            result.append({
                "order_id": order.id,
                "customer_name": customer.name if customer else "Unknown customer",
                "customer_email": customer.email if customer else "",
                "total_amount": float(order.total_amount),
                "status": order.status,
                "payment_status": payment.status if payment else "not_started",
                "shipping_address": order.shipping_address,
                "created_at": order.created_at,
                "items": items,
            })
        return {"orders": result}


@app.get("/admin/dashboard")
def get_admin_dashboard(
    current_user: User = Depends(require_role("admin"))
):
    with SessionLocal() as session:

        # -----------------------------
        # USER STATISTICS
        # -----------------------------

        total_users = session.scalar(
            select(func.count()).select_from(User)
        )

        total_customers = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "customer")
        )

        total_sellers = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "seller")
        )

        total_active_users = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.is_active == True)
        )

        total_inactive_users = session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.is_active == False)
        )

        # -----------------------------
        # PRODUCT STATISTICS
        # -----------------------------

        total_products = session.scalar(
            select(func.count()).select_from(Product)
        )

        approved_products = session.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.approval_status == "approved")
        )

        pending_products = session.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.approval_status == "pending")
        )

        rejected_products = session.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.approval_status == "rejected")
        )

        # -----------------------------
        # ORDER STATISTICS
        # -----------------------------

        total_orders = session.scalar(
            select(func.count()).select_from(Order)
        )

        order_status_rows = session.execute(
            select(
                Order.status,
                func.count().label("count")
            )
            .group_by(Order.status)
        ).all()

        orders_by_status = {
            "placed": 0,
            "confirmed": 0,
            "shipped": 0,
            "delivered": 0
        }

        for status_name, count in order_status_rows:
            if status_name in orders_by_status:
                orders_by_status[status_name] = count

        # -----------------------------
        # REVENUE
        # -----------------------------

        total_revenue = session.scalar(
            select(func.sum(Order.total_amount))
        )

        if total_revenue is None:
            total_revenue = 0

        return {
            "users": {
                "total": total_users,
                "customers": total_customers,
                "sellers": total_sellers,
                "active": total_active_users,
                "inactive": total_inactive_users
            },

            "products": {
                "total": total_products,
                "approved": approved_products,
                "pending": pending_products,
                "rejected": rejected_products
            },

            "orders": {
                "total": total_orders,
                "by_status": orders_by_status
            },

            "revenue": {
                "total": float(total_revenue)
            }
        }

@app.get("/admin/analytics/revenue")
def get_revenue_analytics(
    current_user: User = Depends(require_role("admin"))
):
    from datetime import date, timedelta

    today = date.today()
    start_date = today - timedelta(days=6)

    with SessionLocal() as session:

        daily_rows = session.execute(
            select(
                func.date(Order.created_at).label("date"),
                func.count(Order.id).label("orders"),
                func.sum(Order.total_amount).label("revenue")
            )
            .where(
                func.date(Order.created_at) >= start_date,
                func.date(Order.created_at) <= today
            )
            .group_by(func.date(Order.created_at))
            .order_by(func.date(Order.created_at))
        ).all()

        daily_data = {
            row_date: {
                "orders": orders,
                "revenue": float(revenue or 0)
            }
            for row_date, orders, revenue in daily_rows
        }

        result = []

        for i in range(7):
            current_date = start_date + timedelta(days=i)

            data = daily_data.get(
                current_date,
                {
                    "orders": 0,
                    "revenue": 0
                }
            )

            result.append({
                "date": str(current_date),
                "orders": data["orders"],
                "revenue": data["revenue"]
            })

        return {
            "daily": result
        }
# --------------------------------------------------
# ADMIN USER MANAGEMENT
# --------------------------------------------------
@app.get("/admin/users")
def get_all_users(
    current_user: User = Depends(require_role("admin"))
):
    with SessionLocal() as session:
        users = session.scalars(
            select(User).order_by(User.id)
        ).all()

        return {
            "users": [
                {
                    "id": user.id,
                    "name": user.name,
                    "email": user.email,
                    "role": user.role,
                    "is_active": user.is_active
                }
                for user in users
            ]
        }




# --------------------------------------------------
# ADMIN ROLE MANAGEMENT
# --------------------------------------------------

@app.put("/admin/users/{user_id}/role")
def update_user_role(
    user_id: int,
    role_data: UserRoleUpdate,
    current_user: User = Depends(require_role("admin"))
):
    allowed_roles = {"customer", "seller", "admin"}

    if role_data.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role"
        )

    with SessionLocal() as session:
        user = session.get(User, user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot change role of an inactive user"
            )

        # If an admin is being demoted, make sure
        # at least one other active admin remains.
        if user.role == "admin" and role_data.role != "admin":

            active_admin_count = session.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "admin",
                    User.is_active == True
                )
            )

            if active_admin_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot remove the last active administrator"
                )

        user.role = role_data.role

        session.commit()
        session.refresh(user)

        return {
            "message": "User role updated successfully",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active
            }
        }

@app.put("/admin/users/{user_id}/status")
def update_user_status(
    user_id: int,
    status_data: UserStatusUpdate,
    current_user: User = Depends(require_role("admin"))
):
    with SessionLocal() as session:
        user = session.get(User, user_id)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

        # Prevent an admin from deactivating themselves
        # if they are the last active administrator.
        if (
            user.id == current_user.id
            and not status_data.is_active
        ):
            active_admin_count = session.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "admin",
                    User.is_active == True
                )
            )

            if active_admin_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot deactivate the last active administrator"
                )

        # Prevent deactivating another admin if
        # they are the last active administrator.
        if (
            user.role == "admin"
            and user.is_active
            and not status_data.is_active
        ):
            active_admin_count = session.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "admin",
                    User.is_active == True
                )
            )

            if active_admin_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot deactivate the last active administrator"
                )

        user.is_active = status_data.is_active

        session.commit()
        session.refresh(user)

        return {
            "message": "User status updated successfully",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active
            }
        }   


# --------------------------------------------------
# ADMIN PRODUCT APPROVAL
# --------------------------------------------------

app.include_router(build_review_router(require_role))
