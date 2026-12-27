from uuid import uuid4
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

# Unique customer details for every test run
TEST_EMAIL = f"pytest_{uuid4().hex}@example.com"
TEST_PASSWORD = "TestPass123"
# =====================================
# TEST 9: WEBHOOK EXPIRED TIMESTAMP
# =====================================

def test_webhook_rejects_expired_timestamp():

    timestamp = str(int(time.time()) - 600)

    response = client.post(
        "/api/payments/webhook",
        headers={
            "X-Signature": f"t={timestamp},v1={'0' * 64}"
        },
        json={
            "id": "evt_expired_test",
            "type": "payment.succeeded",
            "data": {
                "order_id": 1,
                "amount": 250
            }
        }
    )

    assert response.status_code == 401

    assert response.json()["detail"] == "Webhook timestamp expired"


# =====================================
# CUSTOMER REGISTRATION FIXTURE
# =====================================

@pytest.fixture(scope="module")
def registered_customer():

    response = client.post(
        "/api/customers",
        json={
            "name": "Pytest Customer",
            "email": TEST_EMAIL,
            "phone": "9876543210",
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 200

    return response.json()


# =====================================
# TEST 1: ROOT API
# =====================================

def test_root():

    response = client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "message": "Tomato Delivery Backend is running!"
    }


# =====================================
# TEST 2: MYSQL CONNECTION
# =====================================

def test_database_connection():

    response = client.get("/db-test")

    assert response.status_code == 200

    assert response.json() == {
        "message": "MySQL Connected Successfully!"
    }


# =====================================
# TEST 3: CUSTOMER REGISTRATION
# =====================================

def test_customer_registration(registered_customer):

    assert registered_customer["name"] == "Pytest Customer"

    assert registered_customer["email"] == TEST_EMAIL

    assert "id" in registered_customer


# =====================================
# TEST 4: CUSTOMER LOGIN
# =====================================

def test_customer_login(registered_customer):

    response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 200

    assert response.json()["message"] == "Login Successful!"

    assert "access_token" in response.json()

    assert response.json()["token_type"] == "bearer"


# =====================================
# TEST 5: JWT AUTHENTICATION
# =====================================

def test_customer_profile(registered_customer):

    # CUSTOMER LOGIN
    login_response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    assert login_response.status_code == 200

    # AUTOMATIC JWT TOKEN GENERATION
    token = login_response.json()["access_token"]

    assert token is not None

    # ACCESS CUSTOMER PROFILE USING JWT
    profile_response = client.get(
        "/api/customers/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert profile_response.status_code == 200

    assert profile_response.json()["message"] == "JWT Authentication Successful!"

    assert profile_response.json()["email"] == TEST_EMAIL

    assert profile_response.json()["name"] == "Pytest Customer"
    # =====================================
# TEST 6: ORDER CREATION
# =====================================

# =====================================
# TEST 6: ORDER CREATION
# =====================================

def test_order_creation(registered_customer):

    login_response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    idempotency_key = f"pytest-order-{uuid4().hex}"

    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": idempotency_key
    }

    order_data = {
        "restaurant_id": 1,
        "total": 250,
        "delivery_lat": 14.4427,
        "delivery_lng": 79.9866
    }

    response = client.post(
        "/api/orders",
        headers=headers,
        json=order_data
    )

    assert response.status_code == 200

    assert response.json()["status"] == "PLACED"

    assert response.json()["customer_id"] == registered_customer["id"]

    assert "id" in response.json()

    print("ORDER CREATED:", response.json())


# =====================================
# TEST 7: IDEMPOTENCY
# =====================================

def test_order_idempotency(registered_customer):

    login_response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    token = login_response.json()["access_token"]

    idempotency_key = f"pytest-idempotency-{uuid4().hex}"

    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": idempotency_key
    }

    order_data = {
        "restaurant_id": 1,
        "total": 300,
        "delivery_lat": 14.4427,
        "delivery_lng": 79.9866
    }

    # FIRST REQUEST
    first_response = client.post(
        "/api/orders",
        headers=headers,
        json=order_data
    )

    # SECOND REQUEST - SAME KEY
    second_response = client.post(
        "/api/orders",
        headers=headers,
        json=order_data
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json()["id"] == second_response.json()["id"]

    print("FIRST ORDER ID:", first_response.json()["id"])
    print("SECOND ORDER ID:", second_response.json()["id"])
    print("IDEMPOTENCY TEST SUCCESSFUL!")
# =====================================
# TEST 8: WEBHOOK INVALID SIGNATURE
# =====================================

def test_webhook_rejects_invalid_signature():

    timestamp = str(int(time.time()))

    response = client.post(
        "/api/payments/webhook",
        headers={
            "X-Signature": f"t={timestamp},v1={'0' * 64}"
        },
        json={
            "id": "evt_invalid_test",
            "type": "payment.succeeded",
            "data": {
                "order_id": 1,
                "amount": 250
            }
        }
    )

    assert response.status_code == 401

    assert response.json()["detail"] == "Invalid webhook signature"
# =====================================
# TEST 10: WEBHOOK INVALID JSON
# =====================================

def test_webhook_rejects_invalid_json():

    import os
    import hmac
    import hashlib

    timestamp = str(int(time.time()))
    raw_body = b"{invalid json"

    secret = os.getenv("PAYMENT_WEBHOOK_SECRET")

    signed_payload = timestamp.encode() + b"." + raw_body

    signature = hmac.new(
        secret.encode(),
        signed_payload,
        hashlib.sha256
    ).hexdigest()

    response = client.post(
        "/api/payments/webhook",
        headers={
            "X-Signature": f"t={timestamp},v1={signature}",
            "Content-Type": "application/json"
        },
        content=raw_body
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON payload"
# =====================================
# TEST 11: WEBHOOK INVALID JSON TYPE
# =====================================

def test_webhook_rejects_json_array():

    import os
    import hmac
    import hashlib

    timestamp = str(int(time.time()))
    raw_body = b'["payment.succeeded"]'

    secret = os.getenv("PAYMENT_WEBHOOK_SECRET")

    signed_payload = timestamp.encode() + b"." + raw_body

    signature = hmac.new(
        secret.encode(),
        signed_payload,
        hashlib.sha256
    ).hexdigest()

    response = client.post(
        "/api/payments/webhook",
        headers={
            "X-Signature": f"t={timestamp},v1={signature}",
            "Content-Type": "application/json"
        },
        content=raw_body
    )

    assert response.status_code == 400

    assert response.json()["detail"] == "Webhook payload must be a JSON object"
# =====================================
# TEST 12: SUCCESSFUL PAYMENT WEBHOOK
# =====================================

def test_webhook_successful_payment(registered_customer):

    import os
    import hmac
    import hashlib
    import json

    # 1. Login customer
    login_response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    token = login_response.json()["access_token"]

    # 2. Create a fresh order
    order_response = client.post(
        "/api/orders",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": f"payment-test-{uuid4().hex}"
        },
        json={
            "restaurant_id": 1,
            "total": 250,
            "delivery_lat": 14.4427,
            "delivery_lng": 79.9866
        }
    )

    assert order_response.status_code == 200

    order_id = order_response.json()["id"]

    # 3. Prepare payment event
    payload = {
        "id": f"evt_success_{uuid4().hex}",
        "type": "payment.succeeded",
        "data": {
            "order_id": order_id,
            "amount": 250
        }
    }

    raw_body = json.dumps(
        payload,
        separators=(",", ":")
    ).encode()

    # 4. Generate valid HMAC signature
    timestamp = str(int(time.time()))

    secret = os.getenv("PAYMENT_WEBHOOK_SECRET")

    signed_payload = timestamp.encode() + b"." + raw_body

    signature = hmac.new(
        secret.encode(),
        signed_payload,
        hashlib.sha256
    ).hexdigest()

    # 5. Send webhook
    response = client.post(
        "/api/payments/webhook",
        headers={
            "X-Signature": f"t={timestamp},v1={signature}",
            "Content-Type": "application/json"
        },
        content=raw_body
    )

    assert response.status_code == 200

    assert response.json()["payment_status"] == "SUCCESS"

    assert response.json()["order_id"] == order_id

    print("SUCCESSFUL PAYMENT:", response.json())
# =====================================
# TEST 13: DUPLICATE PAYMENT WEBHOOK
# =====================================

def test_webhook_prevents_duplicate_payment(registered_customer):

    import os
    import hmac
    import hashlib
    import json

    login_response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    token = login_response.json()["access_token"]

    order_response = client.post(
        "/api/orders",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": f"duplicate-payment-{uuid4().hex}"
        },
        json={
            "restaurant_id": 1,
            "total": 250,
            "delivery_lat": 14.4427,
            "delivery_lng": 79.9866
        }
    )

    order_id = order_response.json()["id"]

    payload = {
        "id": f"evt_duplicate_{uuid4().hex}",
        "type": "payment.succeeded",
        "data": {
            "order_id": order_id,
            "amount": 250
        }
    }

    raw_body = json.dumps(
        payload,
        separators=(",", ":")
    ).encode()

    timestamp = str(int(time.time()))

    secret = os.getenv("PAYMENT_WEBHOOK_SECRET")

    signed_payload = timestamp.encode() + b"." + raw_body

    signature = hmac.new(
        secret.encode(),
        signed_payload,
        hashlib.sha256
    ).hexdigest()

    headers = {
        "X-Signature": f"t={timestamp},v1={signature}",
        "Content-Type": "application/json"
    }

    first_response = client.post(
        "/api/payments/webhook",
        headers=headers,
        content=raw_body
    )

    second_response = client.post(
        "/api/payments/webhook",
        headers=headers,
        content=raw_body
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json()["payment_status"] == "SUCCESS"

    assert second_response.json()["message"] == "Webhook already processed"

    print("DUPLICATE WEBHOOK PROTECTION SUCCESSFUL!")
    # =====================================
# TEST 14: AI CUSTOMER SUPPORT CHATBOT
# =====================================

def test_customer_support_chatbot(registered_customer):

    # 1. Login customer
    login_response = client.post(
        "/api/customers/login",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": f"support-test-{uuid4().hex}"
    }

    # 2. Create a fresh order
    order_response = client.post(
        "/api/orders",
        headers=headers,
        json={
            "restaurant_id": 1,
            "total": 250,
            "delivery_lat": 14.4427,
            "delivery_lng": 79.9866
        }
    )

    assert order_response.status_code == 200

    order_id = order_response.json()["id"]

    # 3. Test different chatbot questions
    questions = [
        ("What is my order status?", "currently"),
        ("What is my payment status?", "payment status"),
        ("When will my order be delivered?", "estimated delivery time"),
        ("Where is my delivery rider?", "rider"),
        ("Can you help me?", "I can help")
    ]

    for question, expected_text in questions:

        response = client.post(
            "/api/support/ask",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json={
                "order_id": order_id,
                "question": question
            }
        )

        assert response.status_code == 200

        result = response.json()

        assert result["order_id"] == order_id
        assert expected_text.lower() in result["answer"].lower()

    print("CUSTOMER SUPPORT CHATBOT TEST PASSED!")