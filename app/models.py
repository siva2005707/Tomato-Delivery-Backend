from sqlalchemy import (
    Column, Integer, String, TIMESTAMP,
    Boolean, Numeric, ForeignKey, UniqueConstraint, func
)
from sqlalchemy.orm import relationship
from app.database import Base


# 1. Customer Model
class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    phone = Column(String(15))
    password_hash = Column(String(255), nullable=False)

    orders = relationship("Order", back_populates="customer")


# 2. Restaurant Model
class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    address = Column(String(500))
    latitude = Column(Numeric(10, 7))
    longitude = Column(Numeric(10, 7))

    orders = relationship("Order", back_populates="restaurant")


# 3. Rider Model
class Rider(Base):
    __tablename__ = "riders"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(15), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    capacity = Column(Integer, default=2)
    is_available = Column(Boolean, default=True)
    latitude = Column(Numeric(10, 7))
    longitude = Column(Numeric(10, 7))
    last_location_update = Column(TIMESTAMP)

    locations = relationship("RiderLocation", back_populates="rider")
    offers = relationship("DispatchOffer", back_populates="rider")


# 4. Order Model
class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        UniqueConstraint(
            "customer_id",
            "idempotency_key",
            name="uq_customer_idempotency_key"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    idempotency_key = Column(String(100), nullable=True)

    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    restaurant_id = Column(Integer, ForeignKey("restaurants.id"), nullable=False)
    total = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), default="PLACED")
    delivery_lat = Column(Numeric(10, 7))
    delivery_lng = Column(Numeric(10, 7))

    # ML estimated delivery time
    estimated_delivery_time_minutes = Column(
        Numeric(6, 2),
        nullable=True
    )

    payment_status = Column(String(20), default="PENDING")
    created_at = Column(TIMESTAMP)

    customer = relationship("Customer", back_populates="orders")
    restaurant = relationship("Restaurant", back_populates="orders")
    payments = relationship("Payment", back_populates="order")
    offers = relationship("DispatchOffer", back_populates="order")


# 5. Payment Model
class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    transaction_id = Column(String(150), unique=True)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_status = Column(String(20), default="PENDING")
    webhook_event_id = Column(String(150), unique=True)
    created_at = Column(TIMESTAMP)

    order = relationship("Order", back_populates="payments")


# 6. Rider Location Model
class RiderLocation(Base):
    __tablename__ = "rider_locations"

    id = Column(Integer, primary_key=True, index=True)
    rider_id = Column(Integer, ForeignKey("riders.id"), nullable=False)
    latitude = Column(Numeric(10, 7), nullable=False)
    longitude = Column(Numeric(10, 7), nullable=False)

    recorded_at = Column(
        TIMESTAMP,
        nullable=False,
        server_default=func.current_timestamp()
    )

    rider = relationship("Rider", back_populates="locations")


# 7. Dispatch Offer Model
class DispatchOffer(Base):
    __tablename__ = "dispatch_offers"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    rider_id = Column(Integer, ForeignKey("riders.id"), nullable=False)
    status = Column(String(20), default="PENDING")
    expires_at = Column(TIMESTAMP, nullable=False)
    created_at = Column(TIMESTAMP)

    order = relationship("Order", back_populates="offers")
    rider = relationship("Rider", back_populates="offers")


# 8. Dispatch Job Model
class DispatchJob(Base):
    __tablename__ = "dispatch_jobs"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(
        Integer,
        ForeignKey("orders.id"),
        nullable=False,
        unique=True
    )
    status = Column(String(20), default="PENDING")
    attempts = Column(Integer, default=0)
    created_at = Column(TIMESTAMP)
    processed_at = Column(TIMESTAMP)