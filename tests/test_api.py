from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

# Unique customer details for every test run
TEST_EMAIL = f"pytest_{uuid4().hex}@example.com"
TEST_PASSWORD = "TestPass123"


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