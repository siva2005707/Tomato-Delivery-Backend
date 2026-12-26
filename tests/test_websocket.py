from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.database import Base
from app.models import Customer, Restaurant, Rider, Order, DispatchOffer


client = TestClient(main.app)


# =====================================
# SQLITE TEST DATABASE
# =====================================

@pytest.fixture
def live_tracking_setup(monkeypatch):

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[main.get_db] = override_get_db

    monkeypatch.setattr(
        main,
        "SessionLocal",
        TestingSessionLocal,
    )

    try:
        with TestingSessionLocal() as db:

            customer = Customer(
                name="WebSocket Customer",
                email="websocket_customer@example.com",
                phone="9000000101",
                password_hash="test_hash",
            )

            restaurant = Restaurant(
                name="WebSocket Restaurant",
                email="websocket_restaurant@example.com",
                address="Test Street",
                latitude=14.4427,
                longitude=79.9866,
            )

            rider = Rider(
                name="WebSocket Rider",
                phone="9000000102",
                password_hash="test_hash",
                capacity=2,
                is_available=True,
                latitude=14.4427,
                longitude=79.9866,
            )

            db.add_all([customer, restaurant, rider])
            db.flush()

            order = Order(
                customer_id=customer.id,
                restaurant_id=restaurant.id,
                total=250.00,
                status="READY_FOR_PICKUP",
                payment_status="SUCCESS",
                delivery_lat=14.4427,
                delivery_lng=79.9866,
                created_at=datetime.now(),
            )

            db.add(order)
            db.flush()

            offer = DispatchOffer(
                order_id=order.id,
                rider_id=rider.id,
                status="ACCEPTED",
                expires_at=datetime.now() + timedelta(minutes=10),
                created_at=datetime.now(),
            )

            db.add(offer)
            db.commit()

            customer_id = customer.id
            rider_id = rider.id
            order_id = order.id

        customer_token = main.create_access_token({
            "sub": str(customer_id),
            "role": "customer",
        })

        rider_token = main.create_access_token({
            "sub": str(rider_id),
            "role": "rider",
        })

        yield {
            "customer_id": customer_id,
            "rider_id": rider_id,
            "order_id": order_id,
            "customer_token": customer_token,
            "rider_token": rider_token,
        }

    finally:
        main.manager.active_connections.clear()
        main.app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# =====================================
# TEST 1: REJECT MISSING TOKEN
# =====================================

def test_websocket_rejects_missing_token():

    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect("/api/orders/1/ws"):
            pass

    assert error.value.code == 1008


# =====================================
# TEST 2: REJECT INVALID TOKEN
# =====================================

def test_websocket_rejects_invalid_token():

    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect(
            "/api/orders/1/ws?token=invalid_token"
        ):
            pass

    assert error.value.code == 1008


# =====================================
# TEST 3: LIVE RIDER LOCATION
# =====================================

def test_websocket_receives_rider_location(live_tracking_setup):

    data = live_tracking_setup

    websocket_url = (
        f"/api/orders/{data['order_id']}/ws"
        f"?token={data['customer_token']}"
    )

    with client.websocket_connect(websocket_url) as websocket:

        response = client.post(
            f"/api/riders/{data['rider_id']}/location",
            headers={
                "Authorization": f"Bearer {data['rider_token']}"
            },
            json={
                "latitude": 14.4430,
                "longitude": 79.9870,
            },
        )

        assert response.status_code == 200

        message = websocket.receive_json()

        assert message["event"] == "RIDER_LOCATION_UPDATED"
        assert message["order_id"] == data["order_id"]
        assert message["rider_id"] == data["rider_id"]
        assert message["latitude"] == pytest.approx(14.4430)
        assert message["longitude"] == pytest.approx(79.9870)
