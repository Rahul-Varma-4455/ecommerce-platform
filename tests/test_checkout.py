

"""Focused tests for checkout availability and price checks."""

import os
from decimal import Decimal
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

# Keep importing the application independent of developer machine secrets.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("JWT_SECRET", "checkout-tests-only")
os.environ.setdefault("RAZORPAY_KEY_ID", "checkout-tests-only")
os.environ.setdefault("RAZORPAY_KEY_SECRET", "checkout-tests-only")

from fastapi import HTTPException

from backend import main
from backend.schemas import (
    CheckoutCreate,
    CustomerAddressCreate,
    OrderStatusUpdate,
    PaymentCancel,
    PaymentVerify,
)


class FakeRows:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, scalar_values, row_values):
        self.scalar_values = iter(scalar_values)
        self.row_values = list(row_values)
        self.row_index = 0
        self.scalar_queries = []
        self.row_queries = []
        self.added = []
        self.deleted = []
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def scalar(self, _query):
        self.scalar_queries.append(_query)
        return next(self.scalar_values)

    def scalars(self, _query):
        self.row_queries.append(_query)
        rows = (
            self.row_values[self.row_index]
            if self.row_index < len(self.row_values)
            else []
        )
        self.row_index += 1
        return FakeRows(rows)

    def add(self, value):
        self.added.append(value)

    def flush(self):
        for value in self.added:
            if isinstance(value, main.Order):
                value.id = 42
            elif isinstance(value, main.OrderFulfillment) and value.id is None:
                value.id = 100 + sum(
                    isinstance(entry, main.OrderFulfillment)
                    for entry in self.added
                )

    def delete(self, value):
        self.deleted.append(value)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def refresh(self, _value):
        pass


def checkout_data(expected_total_paise):
    return CheckoutCreate(
        shipping_address=CustomerAddressCreate(
            recipient_name="Test Customer",
            phone="9876543210",
            address_line1="123 Test Street",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country="India",
        ),
        expected_total_paise=expected_total_paise,
    )


def product(
    *,
    product_id=9,
    seller_id=17,
    price=Decimal("12.34"),
    active=True,
    approval_status="approved",
):
    return SimpleNamespace(
        id=product_id,
        seller_id=seller_id,
        name="Test item",
        price=price,
        is_active=active,
        approval_status=approval_status,
    )


def inventory(quantity=4):
    return SimpleNamespace(product_id=9, quantity=quantity)


def cart_and_item():
    cart = SimpleNamespace(id=3)
    item = SimpleNamespace(cart_id=3, product_id=9, quantity=2)
    return cart, item


def fulfillment(status="payment_pending"):
    return SimpleNamespace(
        id=30,
        order_id=42,
        seller_id=17,
        status=status,
    )


class CheckoutOrderTests(TestCase):
    def call_place_order(self, session, expected_total_paise):
        with patch.object(main, "SessionLocal", return_value=session):
            return main.place_order(
                checkout_data(expected_total_paise),
                SimpleNamespace(id=7),
            )

    def test_rejects_inactive_or_unapproved_products(self):
        cart, item = cart_and_item()
        for unavailable_product in (
            product(active=False),
            product(approval_status="pending"),
            product(approval_status="rejected"),
        ):
            with self.subTest(product=unavailable_product):
                session = FakeSession([cart, unavailable_product], [[item]])

                with self.assertRaises(HTTPException) as raised:
                    self.call_place_order(session, 2468)

                self.assertEqual(raised.exception.status_code, 409)
                self.assertTrue(session.rolled_back)
                self.assertFalse(session.committed)

    def test_rejects_a_total_that_changed_since_cart_was_loaded(self):
        cart, item = cart_and_item()
        session = FakeSession(
            [cart, product(), inventory()],
            [[item]],
        )

        with self.assertRaises(HTTPException) as raised:
            self.call_place_order(session, 2467)

        self.assertEqual(raised.exception.status_code, 409)
        self.assertIn("cart total changed", raised.exception.detail.lower())
        self.assertTrue(session.rolled_back)
        self.assertFalse(session.committed)

    def test_uses_server_price_and_places_order_when_total_matches(self):
        cart, item = cart_and_item()
        stock = inventory()
        session = FakeSession(
            [cart, product(), stock],
            [[item]],
        )

        result = self.call_place_order(session, 2468)

        self.assertEqual(result["order"]["id"], 42)
        self.assertEqual(result["order"]["total_amount"], 24.68)
        self.assertTrue(session.committed)
        self.assertEqual(stock.quantity, 2)
        self.assertEqual(len(session.deleted), 1)
        created_fulfillment = next(
            value for value in session.added
            if isinstance(value, main.OrderFulfillment)
        )
        created_item = next(
            value for value in session.added
            if isinstance(value, main.OrderItem)
        )
        self.assertEqual(created_fulfillment.seller_id, 17)
        self.assertEqual(created_item.fulfillment_id, created_fulfillment.id)

    def test_one_order_creates_a_separate_fulfillment_per_seller(self):
        cart = SimpleNamespace(id=3)
        seller_one_product = product()
        seller_two_product = product(
            product_id=10,
            seller_id=23,
            price=Decimal("5.00"),
        )
        first_item = SimpleNamespace(cart_id=3, product_id=9, quantity=2)
        second_item = SimpleNamespace(cart_id=3, product_id=10, quantity=1)
        first_stock = inventory(quantity=4)
        second_stock = SimpleNamespace(product_id=10, quantity=3)
        session = FakeSession(
            [cart, seller_one_product, first_stock, seller_two_product, second_stock],
            [[first_item, second_item]],
        )

        result = self.call_place_order(session, 2968)

        fulfillments = [
            value for value in session.added
            if isinstance(value, main.OrderFulfillment)
        ]
        order_items = [
            value for value in session.added
            if isinstance(value, main.OrderItem)
        ]
        fulfillment_by_seller = {
            value.seller_id: value.id for value in fulfillments
        }

        self.assertEqual(result["order"]["total_amount"], 29.68)
        self.assertEqual(fulfillment_by_seller.keys(), {17, 23})
        self.assertEqual(len(fulfillments), 2)
        self.assertEqual(
            {item.product_id: item.fulfillment_id for item in order_items},
            {9: fulfillment_by_seller[17], 10: fulfillment_by_seller[23]},
        )


class SellerFulfillmentTests(TestCase):
    def test_shipping_one_seller_keeps_order_confirmed_until_all_are_shipped(self):
        order = SimpleNamespace(id=42, status="confirmed")
        first = fulfillment(status="confirmed")
        second = SimpleNamespace(
            id=31,
            order_id=42,
            seller_id=23,
            status="confirmed",
        )
        successful_payment = SimpleNamespace(status="success")
        first_session = FakeSession([order, first, successful_payment], [[first, second]])

        with patch.object(main, "SessionLocal", return_value=first_session):
            main.update_order_status(
                42,
                OrderStatusUpdate(status="shipped"),
                SimpleNamespace(id=17),
            )

        self.assertEqual(first.status, "shipped")
        self.assertEqual(second.status, "confirmed")
        self.assertEqual(order.status, "confirmed")

        second_session = FakeSession([order, second, successful_payment], [[first, second]])
        with patch.object(main, "SessionLocal", return_value=second_session):
            main.update_order_status(
                42,
                OrderStatusUpdate(status="shipped"),
                SimpleNamespace(id=23),
            )

        self.assertEqual(first.status, "shipped")
        self.assertEqual(second.status, "shipped")
        self.assertEqual(order.status, "shipped")

    def test_seller_cannot_cancel_a_multi_seller_order(self):
        order = SimpleNamespace(id=42, status="payment_pending")
        first = fulfillment()
        second = SimpleNamespace(
            id=31,
            order_id=42,
            seller_id=23,
            status="payment_pending",
        )
        session = FakeSession([order], [[first, second]])

        with patch.object(main, "SessionLocal", return_value=session):
            with self.assertRaises(HTTPException) as raised:
                main.seller_cancel_order(42, SimpleNamespace(id=17))

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(order.status, "payment_pending")
        self.assertFalse(session.committed)


def payment_record():
    order = SimpleNamespace(
        id=42,
        user_id=7,
        total_amount=Decimal("24.68"),
        status="payment_pending",
    )
    payment = SimpleNamespace(
        id=13,
        order_id=42,
        payment_gateway="razorpay",
        gateway_order_id="order_test_42",
        gateway_payment_id=None,
        amount=Decimal("24.68"),
        status="created",
    )
    return order, payment


def payment_callback():
    return PaymentVerify(
        order_id=42,
        razorpay_order_id="order_test_42",
        razorpay_payment_id="pay_test_42",
        razorpay_signature="signed-by-razorpay",
    )


def gateway_payment(*, status="captured", captured=True, amount=2468,
                    currency="INR", order_id="order_test_42"):
    return {
        "id": "pay_test_42",
        "order_id": order_id,
        "amount": amount,
        "currency": currency,
        "status": status,
        "captured": captured,
    }


class PaymentVerificationTests(TestCase):
    def run_verification(self, session, gateway_response):
        with (
            patch.object(main, "SessionLocal", return_value=session),
            patch.object(main.razorpay_client.utility, "verify_payment_signature"),
            patch.object(
                main.razorpay_client.payment,
                "fetch",
                return_value=gateway_response,
            ) as fetch,
        ):
            result = main.verify_payment(
                payment_callback(),
                SimpleNamespace(id=7),
            )
        return result, fetch

    def test_marks_order_paid_only_after_matching_captured_payment(self):
        order, payment = payment_record()
        session = FakeSession([order, payment], [[fulfillment()]])

        result, fetch = self.run_verification(session, gateway_payment())

        self.assertEqual(fetch.call_args.args, ("pay_test_42",))
        self.assertEqual(payment.status, "success")
        self.assertEqual(payment.gateway_payment_id, "pay_test_42")
        self.assertEqual(order.status, "confirmed")
        self.assertTrue(session.committed)
        self.assertEqual(result["payment"]["status"], "success")
        self.assertTrue(all(
            row_query._for_update_arg is not None
            for row_query in session.row_queries
        ))
        self.assertTrue(
            all(query._for_update_arg is not None for query in session.scalar_queries)
        )

    def test_accepts_a_captured_retry_after_checkout_was_dismissed(self):
        order, payment = payment_record()
        payment.status = "cancelled"
        session = FakeSession([order, payment], [[fulfillment()]])

        self.run_verification(session, gateway_payment())

        self.assertEqual(payment.status, "success")
        self.assertEqual(order.status, "confirmed")
        self.assertTrue(session.committed)

    def test_rejects_payment_with_wrong_amount_or_currency(self):
        for response in (
            gateway_payment(amount=2467),
            gateway_payment(currency="USD"),
            gateway_payment(order_id="order_someone_else"),
        ):
            with self.subTest(response=response):
                order, payment = payment_record()
                session = FakeSession([order, payment], [])

                with self.assertRaises(HTTPException) as raised:
                    self.run_verification(session, response)

                self.assertEqual(raised.exception.status_code, 409)
                self.assertEqual(payment.status, "created")
                self.assertEqual(order.status, "payment_pending")
                self.assertFalse(session.committed)

    def test_captures_an_authorized_payment_before_confirming_order(self):
        order, payment = payment_record()
        session = FakeSession([order, payment], [[fulfillment()]])
        captured_response = gateway_payment()

        with (
            patch.object(main, "SessionLocal", return_value=session),
            patch.object(main.razorpay_client.utility, "verify_payment_signature"),
            patch.object(
                main.razorpay_client.payment,
                "fetch",
                return_value=gateway_payment(status="authorized", captured=False),
            ),
            patch.object(
                main.razorpay_client.payment,
                "capture",
                return_value=captured_response,
            ) as capture,
        ):
            main.verify_payment(payment_callback(), SimpleNamespace(id=7))

        capture.assert_called_once_with(
            "pay_test_42",
            2468,
            {"currency": "INR"},
        )
        self.assertEqual(payment.status, "success")
        self.assertTrue(session.committed)

    def test_does_not_mark_uncaptured_payment_as_successful(self):
        order, payment = payment_record()
        session = FakeSession([order, payment], [[fulfillment()]])

        with (
            patch.object(main, "SessionLocal", return_value=session),
            patch.object(main.razorpay_client.utility, "verify_payment_signature"),
            patch.object(
                main.razorpay_client.payment,
                "fetch",
                return_value=gateway_payment(status="authorized", captured=False),
            ),
            patch.object(
                main.razorpay_client.payment,
                "capture",
                return_value=gateway_payment(status="authorized", captured=False),
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                main.verify_payment(payment_callback(), SimpleNamespace(id=7))

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(payment.status, "created")
        self.assertEqual(order.status, "payment_pending")
        self.assertFalse(session.committed)

    def test_customer_cancellation_locks_and_cancels_order_and_payment(self):
        order, payment = payment_record()
        item = SimpleNamespace(product_id=9, quantity=2)
        stock = inventory(quantity=0)
        session = FakeSession([order, payment, stock], [[fulfillment()], [item]])

        with patch.object(main, "SessionLocal", return_value=session):
            result = main.cancel_my_order(42, SimpleNamespace(id=7))

        self.assertEqual(result["order"]["status"], "cancelled")
        self.assertEqual(payment.status, "cancelled")
        self.assertEqual(stock.quantity, 2)
        self.assertTrue(session.committed)
        self.assertTrue(
            all(query._for_update_arg is not None for query in session.scalar_queries)
        )

    def test_cancelled_order_cannot_be_confirmed_by_later_callback(self):
        order, payment = payment_record()
        item = SimpleNamespace(product_id=9, quantity=2)
        stock = inventory(quantity=0)
        cancellation_session = FakeSession(
            [order, payment, stock],
            [[fulfillment()], [item]],
        )
        with patch.object(main, "SessionLocal", return_value=cancellation_session):
            main.cancel_my_order(42, SimpleNamespace(id=7))

        verification_session = FakeSession([order, payment], [[fulfillment()]])
        with (
            patch.object(main, "SessionLocal", return_value=verification_session),
            patch.object(main.razorpay_client.utility, "verify_payment_signature") as verify_signature,
            patch.object(main.razorpay_client.payment, "fetch") as fetch,
        ):
            with self.assertRaises(HTTPException) as raised:
                main.verify_payment(payment_callback(), SimpleNamespace(id=7))

        self.assertEqual(raised.exception.status_code, 409)
        verify_signature.assert_not_called()
        fetch.assert_not_called()
        self.assertEqual(stock.quantity, 2)
        self.assertFalse(verification_session.committed)

    def test_verified_order_cannot_be_cancelled_afterward(self):
        order, payment = payment_record()
        verification_session = FakeSession([order, payment], [[fulfillment()]])
        self.run_verification(verification_session, gateway_payment())

        cancellation_session = FakeSession([order], [])
        with patch.object(main, "SessionLocal", return_value=cancellation_session):
            with self.assertRaises(HTTPException) as raised:
                main.cancel_my_order(42, SimpleNamespace(id=7))

        self.assertEqual(raised.exception.status_code, 400)
        self.assertFalse(cancellation_session.committed)
        self.assertEqual(order.status, "confirmed")

    def test_payment_dismissal_does_not_reset_a_confirmed_order(self):
        order, payment = payment_record()
        order.status = "confirmed"
        payment.status = "success"
        session = FakeSession([order], [])

        with patch.object(main, "SessionLocal", return_value=session):
            with self.assertRaises(HTTPException) as raised:
                main.cancel_payment(PaymentCancel(order_id=42), SimpleNamespace(id=7))

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(order.status, "confirmed")
        self.assertFalse(session.committed)

    def test_payment_dismissal_locks_pending_order_and_payment(self):
        order, payment = payment_record()
        session = FakeSession([order, payment], [[fulfillment()]])

        with patch.object(main, "SessionLocal", return_value=session):
            result = main.cancel_payment(
                PaymentCancel(order_id=42),
                SimpleNamespace(id=7),
            )

        self.assertEqual(result["payment"]["status"], "cancelled")
        self.assertEqual(order.status, "payment_pending")
        self.assertTrue(session.committed)
        self.assertTrue(
            all(query._for_update_arg is not None for query in session.scalar_queries)
        )

    def test_gateway_fetch_failure_leaves_payment_retryable(self):
        order, payment = payment_record()
        session = FakeSession([order, payment], [])
        with (
            patch.object(main, "SessionLocal", return_value=session),
            patch.object(main.razorpay_client.utility, "verify_payment_signature"),
            patch.object(
                main.razorpay_client.payment,
                "fetch",
                side_effect=RuntimeError("gateway unavailable"),
            ),
        ):
            with self.assertRaises(HTTPException) as raised:
                main.verify_payment(payment_callback(), SimpleNamespace(id=7))

        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(payment.status, "created")
        self.assertFalse(session.committed)


if __name__ == "__main__":
    import unittest

    unittest.main()
