from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import (
    Customer,
    Restaurant,
    Rider,
    Order,
    DispatchOffer,
    DispatchJob,
)
from app.worker import (
    process_dispatch_jobs,
    process_expired_offers,
)


# =====================================
# TEST DATABASE
# =====================================

@pytest.fixture
def db():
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

    session = TestingSessionLocal()
    session.info["testing_session_factory"] = TestingSessionLocal

    try:
        yield session
    finally:
       
        session.expunge_all()
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# =====================================
# TEST DATA
# =====================================

@pytest.fixture
def setup_dispatch(db):

    customer = Customer(
        name="Test Customer",
        email="dispatch_test@example.com",
        phone="9000000001",
        password_hash="test_hash",
    )

    restaurant = Restaurant(
        name="Test Restaurant",
        email="restaurant_test@example.com",
        address="Test Street",
        latitude=12.9716,
        longitude=77.5946,
    )

    rider_near = Rider(
        name="Nearest Rider",
        phone="9000000002",
        password_hash="test_hash",
        capacity=2,
        is_available=True,
        latitude=12.9720,
        longitude=77.5950,
    )

    rider_far = Rider(
        name="Far Rider",
        phone="9000000003",
        password_hash="test_hash",
        capacity=2,
        is_available=True,
        latitude=13.0000,
        longitude=77.6000,
    )

    db.add_all([
        customer,
        restaurant,
        rider_near,
        rider_far,
    ])

    db.flush()

    order = Order(
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        total=250.00,
        status="READY_FOR_PICKUP",
        payment_status="SUCCESS",
        created_at=datetime.now(),
    )

    db.add(order)
    db.flush()

    job = DispatchJob(
        order_id=order.id,
        status="PENDING",
        attempts=0,
        created_at=datetime.now(),
    )

    db.add(job)
    db.commit()

    return {
        "customer": customer,
        "restaurant": restaurant,
        "rider_near": rider_near,
        "rider_far": rider_far,
        "order": order,
        "job": job,
    }


# =====================================
# TEST 1: NEAREST RIDER SELECTION
# =====================================

def test_nearest_rider_receives_offer(
    db,
    setup_dispatch,
    monkeypatch,
):

    from app import worker

    data = setup_dispatch

    monkeypatch.setattr(
        worker,
        "SessionLocal",
        lambda: db.info["testing_session_factory"](),
    )

    process_dispatch_jobs()

    offer = (
        db.query(DispatchOffer)
        .filter(
            DispatchOffer.order_id
            == data["order"].id
        )
        .first()
    )

    assert offer is not None

    assert offer.rider_id == data["rider_near"].id

    assert offer.status == "PENDING"

    assert offer.expires_at > datetime.now()

    assert offer.expires_at <= (
        datetime.now() + timedelta(seconds=31)
    )


# =====================================
# TEST 2: NO RIDER AVAILABLE
# =====================================

def test_no_rider_changes_job_to_waiting(
    db,
    setup_dispatch,
    monkeypatch,
):

    from app import worker

    data = setup_dispatch

    data["rider_near"].is_available = False
    data["rider_far"].is_available = False

    db.commit()

    monkeypatch.setattr(
        worker,
        "SessionLocal",
        lambda: db.info["testing_session_factory"](),
    )

    process_dispatch_jobs()

    db.refresh(data["job"])

    assert data["job"].status == "WAITING"

    offer_count = (
        db.query(DispatchOffer)
        .filter(
            DispatchOffer.order_id
            == data["order"].id
        )
        .count()
    )

    assert offer_count == 0


# =====================================
# TEST 3: RIDER CAPACITY
# =====================================

def test_full_capacity_rider_is_not_selected(
    db,
    setup_dispatch,
    monkeypatch,
):

    from app import worker

    data = setup_dispatch

    # Fill the nearest rider's capacity.

    for index in range(2):

        existing_order = Order(
            customer_id=data["customer"].id,
            restaurant_id=data["restaurant"].id,
            total=100.00,
            status="READY_FOR_PICKUP",
            payment_status="SUCCESS",
            created_at=datetime.now(),
        )

        db.add(existing_order)
        db.flush()

        existing_offer = DispatchOffer(
            order_id=existing_order.id,
            rider_id=data["rider_near"].id,
            status="ACCEPTED",
            expires_at=(
                datetime.now()
                + timedelta(minutes=10)
            ),
            created_at=datetime.now(),
        )

        db.add(existing_offer)

    db.commit()

    monkeypatch.setattr(
        worker,
        "SessionLocal",
        lambda: db.info["testing_session_factory"](),
    )

    process_dispatch_jobs()

    offer = (
        db.query(DispatchOffer)
        .filter(
            DispatchOffer.order_id
            == data["order"].id
        )
        .first()
    )

    assert offer is not None

    assert offer.rider_id == data["rider_far"].id


# =====================================
# TEST 4: EXPIRED OFFER
# =====================================

def test_expired_offer_requeues_job(
    db,
    setup_dispatch,
):

    data = setup_dispatch

    old_offer = DispatchOffer(
        order_id=data["order"].id,
        rider_id=data["rider_near"].id,
        status="PENDING",
        expires_at=(
            datetime.now() - timedelta(seconds=10)
        ),
        created_at=datetime.now() - timedelta(minutes=1),
    )

    db.add(old_offer)

    data["job"].status = "PROCESSED"
    data["job"].attempts = 1

    db.commit()

    process_expired_offers(db)

    db.refresh(old_offer)
    db.refresh(data["job"])

    assert old_offer.status == "EXPIRED"

    assert data["job"].status == "PENDING"

    assert data["job"].processed_at is None