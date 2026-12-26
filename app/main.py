from pathlib import Path
from datetime import datetime
import os
import hmac
import hashlib
import uuid
import math
import json
from decimal import Decimal, InvalidOperation
import jwt

from dotenv import load_dotenv

# =====================================
# LOAD ENVIRONMENT VARIABLES
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, override=True)

# =====================================
# FASTAPI IMPORTS
# =====================================

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Header,
    Request,
    WebSocket,
    WebSocketDisconnect
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

# =====================================
# DATABASE
# =====================================

from app.database import engine, get_db, SessionLocal

# =====================================
# MODELS
# =====================================

from app.models import (
    Customer,
    Order,
    Restaurant,
    Rider,
    RiderLocation,
    DispatchOffer,
    DispatchJob,
    Payment
)

# =====================================
# SCHEMAS
# =====================================
from app.schemas import (
    CustomerCreate,
    CustomerResponse,
    CustomerLogin,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    RiderLocationUpdate,
    OrderTrackingResponse,
    RiderLogin,
    EvalActorsRequest
)
# =====================================
# SECURITY
# =====================================

from app.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_customer,
    get_current_rider,
    SECRET_KEY,
    ALGORITHM
)
# =====================================
# MACHINE LEARNING
# =====================================

from app.ml.predict import predict_delivery_time
from app.ml.routes import router as ml_router

# =====================================
# DISTANCE CALCULATION (HAVERSINE)
# =====================================

def calculate_distance_km(lat1, lon1, lat2, lon2):

    earth_radius = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return round(earth_radius * c, 2)


# =====================================
# FASTAPI APPLICATION
# =====================================

app = FastAPI(
    title="Tomato Delivery Backend",
    description="Real-Time Food Delivery Backend API",
    version="1.0.0"
)

app.include_router(ml_router)
# =====================================
# EVALUATOR ACTORS ENDPOINT
# =====================================

@app.post("/api/eval/actors")
def create_eval_actors(
    payload: EvalActorsRequest,
    db: Session = Depends(get_db)
):

    if os.getenv("ENABLE_EVAL_ENDPOINTS", "false").lower() != "true":
        raise HTTPException(
            status_code=404,
            detail="Evaluator endpoints are disabled"
        )

    customers = []
    restaurants = []
    riders = []

    try:
        # CREATE CUSTOMERS
        for i in range(payload.customers):
            password = uuid.uuid4().hex

            customer = Customer(
                name=f"Eval Customer {i + 1}",
                email=f"eval_customer_{uuid.uuid4().hex}@example.com",
                phone=str(uuid.uuid4().int % 10**10).zfill(10),
                password_hash=hash_password(password)
            )

            db.add(customer)
            db.flush()

            customers.append({
                "id": customer.id,
                "token": create_access_token({
                    "sub": str(customer.id),
                    "role": "customer"
                })
            })

        # CREATE RESTAURANTS
        for i in range(payload.restaurants):
            restaurant = Restaurant(
                name=f"Eval Restaurant {i + 1}",
                email=f"eval_restaurant_{uuid.uuid4().hex}@example.com",
                latitude=Decimal(str(payload.near.lat)),
                longitude=Decimal(str(payload.near.lng))
            )

            db.add(restaurant)
            db.flush()

            restaurants.append({
                "id": restaurant.id
            })

        # CREATE RIDERS
        for i in range(payload.riders):
            password = uuid.uuid4().hex

            rider = Rider(
                name=f"Eval Rider {i + 1}",
                phone=str(uuid.uuid4().int % 10**10).zfill(10),
                password_hash=hash_password(password),
                capacity=payload.rider_capacity,
                is_available=True,
                latitude=Decimal(str(payload.near.lat)),
                longitude=Decimal(str(payload.near.lng)),
                last_location_update=datetime.now()
            )

            db.add(rider)
            db.flush()

            riders.append({
                "id": rider.id,
                "token": create_access_token({
                    "sub": str(rider.id),
                    "role": "rider"
                })
            })

        db.commit()

        return {
            "customers": customers,
            "restaurants": restaurants,
            "riders": riders
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create evaluator actors"
        )


# =====================================
# WEBSOCKET CONNECTION MANAGER
# =====================================

class ConnectionManager:

    def __init__(self):
        self.active_connections = {}

    async def connect(self, order_id: int, websocket: WebSocket):

        await websocket.accept()

        if order_id not in self.active_connections:
            self.active_connections[order_id] = []

        self.active_connections[order_id].append(websocket)

    def disconnect(self, order_id: int, websocket: WebSocket):

        if order_id in self.active_connections:

            if websocket in self.active_connections[order_id]:
                self.active_connections[order_id].remove(websocket)

            if not self.active_connections[order_id]:
                del self.active_connections[order_id]

    async def broadcast(self, order_id: int, data: dict):

        connections = self.active_connections.get(order_id, [])

        for connection in connections.copy():

            try:
                await connection.send_json(data)

            except Exception:
                self.disconnect(order_id, connection)


manager = ConnectionManager()
# =====================================
# SECURE CUSTOMER ORDER TRACKING
# =====================================

@app.websocket("/api/orders/{order_id}/ws")
async def order_tracking_websocket(
    websocket: WebSocket,
    order_id: int
):

    token = websocket.query_params.get("token")

    # 1. Check JWT token exists
    if not token:
        await websocket.close(code=1008)
        return

    db = SessionLocal()

    try:

        # 2. Validate customer JWT token
        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM]
            )

            customer_id = payload.get("sub")
            role = payload.get("role")

            # Only customers can access order tracking
            if not customer_id or role != "customer":
                await websocket.close(code=1008)
                return

            customer_id = int(customer_id)

        except (
            jwt.InvalidTokenError,
            ValueError,
            TypeError
        ):
            await websocket.close(code=1008)
            return

        # 3. Verify customer owns this order
        order = db.query(Order).filter(
            Order.id == order_id,
            Order.customer_id == customer_id
        ).first()

        if order is None:
            await websocket.close(code=1008)
            return

    finally:
        db.close()

    # 4. Accept authorized customer connection
    await manager.connect(order_id, websocket)

    try:

        # 5. Keep connection alive
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    finally:

        # 6. Always remove disconnected connection
        manager.disconnect(order_id, websocket)
# =====================================
# HOME API
# =====================================

@app.get("/")
def home():

    return {
        "message": "Tomato Delivery Backend is running!"
    }


# =====================================
# DATABASE TEST
# =====================================

@app.get("/db-test")
def test_database():

    with engine.connect():

        return {
            "message": "MySQL Connected Successfully!"
        }


@app.get("/db-session-test")
def test_db_session(db: Session = Depends(get_db)):

    return {
        "message": "Database Session Working Successfully!"
    }


# =====================================
# CUSTOMER REGISTRATION
# =====================================

@app.post("/api/customers", response_model=CustomerResponse)
def create_customer(
    customer: CustomerCreate,
    db: Session = Depends(get_db)
):

    existing_customer = db.query(Customer).filter(
        Customer.email == customer.email
    ).first()

    if existing_customer:

        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    new_customer = Customer(
        name=customer.name,
        email=customer.email,
        phone=customer.phone,
        password_hash=hash_password(customer.password)
    )

    try:

        db.add(new_customer)
        db.commit()
        db.refresh(new_customer)

        return new_customer

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Customer registration conflict"
        )
# =====================================
# CUSTOMER LOGIN
# =====================================

@app.post("/api/customers/login")
def customer_login(
    customer: CustomerLogin,
    db: Session = Depends(get_db)
):

    # 1. Find customer by email
    existing_customer = db.query(Customer).filter(
        Customer.email == customer.email
    ).first()

    # 2. Check customer exists
    if not existing_customer:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # 3. Verify password
    if not verify_password(
        customer.password,
        existing_customer.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # 4. Generate customer JWT token
    access_token = create_access_token(
        data={
            "sub": str(existing_customer.id),
            "role": "customer"
        }
    )

    # 5. Return login response
    return {
        "message": "Login Successful!",
        "access_token": access_token,
        "token_type": "bearer"
    }
# =====================================
# RIDER LOGIN
# =====================================

@app.post("/api/riders/login")
def rider_login(
    rider: RiderLogin,
    db: Session = Depends(get_db)
):

    existing_rider = db.query(Rider).filter(
        Rider.phone == rider.phone
    ).first()

    if not existing_rider:
        raise HTTPException(
            status_code=401,
            detail="Invalid phone number or password"
        )

    if not verify_password(
        rider.password,
        existing_rider.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid phone number or password"
        )

    access_token = create_access_token(
        data={
            "sub": str(existing_rider.id),
            "role": "rider"
        }
    )

    return {
        "message": "Rider Login Successful!",
        "access_token": access_token,
        "token_type": "bearer",
        "rider_id": existing_rider.id,
        "rider_name": existing_rider.name
    }

# =====================================
# CUSTOMER PROFILE
# =====================================

@app.get("/api/customers/me")
def get_my_profile(
    current_customer: Customer = Depends(get_current_customer)
):

    return {
        "message": "JWT Authentication Successful!",
        "customer_id": current_customer.id,
        "name": current_customer.name,
        "email": current_customer.email
    }


# =====================================
# CREATE ORDER WITH IDEMPOTENCY + ML ETA
# =====================================

@app.post("/api/orders", response_model=OrderResponse)
def create_order(
    order: OrderCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=100
    ),
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer)
):

    existing_order = db.query(Order).filter(
        Order.customer_id == current_customer.id,
        Order.idempotency_key == idempotency_key
    ).first()

    if existing_order:
        return existing_order

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == order.restaurant_id
    ).first()

    if not restaurant:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if restaurant.latitude is None or restaurant.longitude is None:

        raise HTTPException(
            status_code=400,
            detail="Restaurant location is not configured"
        )

    distance_km = calculate_distance_km(
        restaurant.latitude,
        restaurant.longitude,
        order.delivery_lat,
        order.delivery_lng
    )

    try:

        estimated_time = predict_delivery_time(
            distance_km=distance_km,
            traffic_level=3,
            weather_level=2
        )

    except Exception as error:

        print("ML PREDICTION ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Delivery time prediction failed"
        )

    new_order = Order(
        customer_id=current_customer.id,
        restaurant_id=order.restaurant_id,
        total=order.total,
        delivery_lat=order.delivery_lat,
        delivery_lng=order.delivery_lng,
        estimated_delivery_time_minutes=estimated_time,
        status="PLACED",
        payment_status="PENDING",
        idempotency_key=idempotency_key
    )

    try:

        db.add(new_order)
        db.flush()

        new_job = DispatchJob(
            order_id=new_order.id,
            status="PENDING"
        )

        db.add(new_job)

        db.commit()
        db.refresh(new_order)

        return new_order

    except IntegrityError:

        db.rollback()

        existing_order = db.query(Order).filter(
            Order.customer_id == current_customer.id,
            Order.idempotency_key == idempotency_key
        ).first()

        if existing_order:
            return existing_order

        raise HTTPException(
            status_code=409,
            detail="Database conflict while creating order"
        )


# =====================================
# CUSTOMER ORDER CANCELLATION
# =====================================

@app.post(
    "/api/orders/{order_id}/status",
    response_model=OrderResponse
)
def update_order_status(
    order_id: int,
    status_update: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer)
):

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:

        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.customer_id != current_customer.id:

        raise HTTPException(
            status_code=403,
            detail="You cannot update this order"
        )

    if status_update.status != "CANCELLED":

        raise HTTPException(
            status_code=403,
            detail="Customers can only cancel orders"
        )

    if order.status != "PLACED":

        raise HTTPException(
            status_code=400,
            detail="Order cannot be cancelled at this stage"
        )

    accepted_offer = db.query(DispatchOffer).filter(
        DispatchOffer.order_id == order_id,
        DispatchOffer.status == "ACCEPTED"
    ).first()

    if accepted_offer:

        raise HTTPException(
            status_code=400,
            detail="Order already assigned to a rider"
        )

    try:

        order.status = "CANCELLED"

        dispatch_job = db.query(DispatchJob).filter(
            DispatchJob.order_id == order_id
        ).first()

        if dispatch_job and dispatch_job.status == "PENDING":
            dispatch_job.status = "CANCELLED"

        pending_offers = db.query(DispatchOffer).filter(
            DispatchOffer.order_id == order_id,
            DispatchOffer.status == "PENDING"
        ).all()

        for offer in pending_offers:
            offer.status = "EXPIRED"

        db.commit()
        db.refresh(order)

        return order

    except Exception:

        db.rollback()
        raise

# =====================================
# ADMIN ORDER LIFECYCLE
# =====================================

@app.post("/api/orders/{order_id}/lifecycle")
def update_order_lifecycle(
    order_id: int,
    status_update: OrderStatusUpdate,
    admin_key: str = Header(..., alias="X-Admin-Key"),
    db: Session = Depends(get_db)
):
    # 1. Verify admin key.
    expected_key = os.getenv("ORDER_STATUS_ADMIN_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=500,
            detail="Admin key is not configured on the server"
        )

    if not hmac.compare_digest(
        admin_key.strip(),
        expected_key.strip()
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid admin key"
        )

    # 2. Find order.
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # 3. Define valid order transitions.
    transitions = {
        "PLACED": "CONFIRMED",
        "CONFIRMED": "PREPARING",
        "PREPARING": "READY_FOR_PICKUP",
        "READY_FOR_PICKUP": "PICKED_UP",
        "PICKED_UP": "DELIVERED"
    }

    previous_status = order.status
    next_status = transitions.get(previous_status)

    if next_status is None:
        raise HTTPException(
            status_code=400,
            detail="Order cannot move to another status"
        )

    if status_update.status != next_status:
        raise HTTPException(
            status_code=400,
            detail=f"Next allowed status: {next_status}"
        )

    # 4. Find accepted rider offer when required.
    accepted_offer = None

    if status_update.status in ["PICKED_UP", "DELIVERED"]:

        accepted_offer = db.query(DispatchOffer).filter(
            DispatchOffer.order_id == order_id,
            DispatchOffer.status == "ACCEPTED"
        ).first()

        if not accepted_offer:
            raise HTTPException(
                status_code=400,
                detail="Order must have an accepted rider offer"
            )

    try:

        # 5. Update order status.
        order.status = status_update.status

        # 6. Handle delivery completion.
        if status_update.status == "DELIVERED":

            # Mark offer as completed.
            accepted_offer.status = "COMPLETED"

            # Find assigned rider.
            rider = db.query(Rider).filter(
                Rider.id == accepted_offer.rider_id
            ).first()

            if rider:

            # Count remaining reserved deliveries.
                reserved_delivery_count = (
                    db.query(DispatchOffer)
                    .join(
                        Order,
                        DispatchOffer.order_id == Order.id
                    )
                    .filter(
                        DispatchOffer.rider_id == rider.id,
                        DispatchOffer.status.in_(
                            ["PENDING", "ACCEPTED"]
                        ),
                        Order.status.notin_(
                            ["DELIVERED", "CANCELLED"]
                        )
                    )
                    .count()
                )

                # Rider is available if capacity is not full.
                rider.is_available = (
                    reserved_delivery_count < rider.capacity
                )
        # 7. Save database changes.
        db.commit()
        db.refresh(order)

        return {
            "message": "Order status updated successfully!",
            "order_id": order.id,
            "previous_status": previous_status,
            "current_status": order.status
        }

    except Exception:

        db.rollback()
        raise
# =====================================
# GET ORDER DETAILS
# =====================================

@app.get("/api/orders/{order_id}", response_model=OrderResponse)
def get_order_details(
    order_id: int,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer)
):

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:

        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.customer_id != current_customer.id:

        raise HTTPException(
            status_code=403,
            detail="You cannot view this order"
        )

    return order

# =====================================
# DISABLE SIMULATED PAYMENT CONFIRMATION
# =====================================

@app.post("/api/orders/{order_id}/payment")
def create_payment(
    order_id: int,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer)
):

    raise HTTPException(
        status_code=409,
        detail="Payment must be confirmed through the verified payment provider webhook"
    )
        
# =====================================
# PAYMENT PROVIDER WEBHOOK
# =====================================

@app.post("/api/payments/webhook")
async def payment_webhook(
    request: Request,
    x_signature: str = Header(None, alias="X-Signature"),
    db: Session = Depends(get_db)
):

    # 1. Get webhook secret
    webhook_secret = os.getenv("PAYMENT_WEBHOOK_SECRET")

    if not webhook_secret:
        raise HTTPException(
            status_code=500,
            detail="Payment webhook is not configured"
        )

    # 2. Read original request body
    raw_body = await request.body()

    # 3. Verify signature header
    if not x_signature:
        raise HTTPException(
            status_code=401,
            detail="Missing webhook signature"
        )

    try:
        signature_parts = dict(
            part.split("=", 1)
            for part in x_signature.split(",")
        )

        timestamp = signature_parts["t"]
        
        timestamp_value = int(timestamp)

        # Reject webhook requests older than 5 minutes
        if abs(datetime.now().timestamp() - timestamp_value) > 300:
            raise HTTPException(
                status_code=401,
                detail="Webhook timestamp expired"
            )
        received_signature = signature_parts["v1"]

        signed_payload = timestamp.encode() + b"." + raw_body

        expected_signature = hmac.new(
            webhook_secret.encode(),
            signed_payload,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            expected_signature,
            received_signature
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid webhook signature"
            )
    except (ValueError, KeyError):
        raise HTTPException(
            status_code=400,
            detail="Invalid signature format"
        )
        

    # 4. Parse webhook JSON
    try:
        payload = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload"
        )
        
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Webhook payload must be a JSON object"
        )
    # 5. Validate event
    if payload.get("type") != "payment.succeeded":
        return {"message": "Event ignored"}

    event_id = payload.get("id")
    data = payload.get("data", {})

    if not event_id or not isinstance(data, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid payment event"
        )

    try:
        order_id = int(data["order_id"])
        amount = Decimal(str(data["amount"]))

        if not amount.is_finite() or amount <= 0:
            raise ValueError()

    except (KeyError, TypeError, ValueError, InvalidOperation):
        raise HTTPException(
            status_code=400,
            detail="Invalid payment details"
        )

    # 6. Prevent duplicate webhook processing
    existing_event = (
        db.query(Payment)
        .filter(
            Payment.webhook_event_id == str(event_id)
        )
        .first()
    )

    if existing_event:
        return {
            "message": "Webhook already processed",
            "payment_status": existing_event.payment_status
        }

    # 7. Find order
    order = db.query(Order).filter(
        Order.id == order_id
    ).with_for_update().first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Cannot process payment for cancelled order"
        )

    # 8. Verify payment amount
    if amount != Decimal(str(order.total)):
        raise HTTPException(
            status_code=400,
            detail="Payment amount does not match order total"
        )

    # 9. Create successful payment record
    try:

        new_payment = Payment(
            order_id=order.id,
            transaction_id="WEBHOOK-" + str(event_id),
            amount=amount,
            payment_status="SUCCESS",
            webhook_event_id=str(event_id),
            created_at=datetime.now()
        )

        db.add(new_payment)

        order.payment_status = "SUCCESS"

        db.commit()

        return {
            "message": "Payment webhook processed successfully",
            "order_id": order.id,
            "payment_status": "SUCCESS",
            "event_id": event_id
        }

    except IntegrityError:
        db.rollback()

        existing_event = db.query(Payment).filter(
            Payment.webhook_event_id == str(event_id)
        ).first()

        if existing_event:
            return {
                "message": "Webhook already processed",
                "payment_status": existing_event.payment_status
            }

        raise HTTPException(
            status_code=409,
            detail="Duplicate payment transaction"
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Payment webhook processing failed"
        )

# =====================================
# GET PAYMENT DETAILS
# =====================================

@app.get("/api/orders/{order_id}/payment")
def get_payment_details(
    order_id: int,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer)
):

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:

        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.customer_id != current_customer.id:

        raise HTTPException(
            status_code=403,
            detail="You cannot view this payment"
        )

    payment = db.query(Payment).filter(
        Payment.order_id == order_id
    ).order_by(
        Payment.id.desc()
    ).first()

    if not payment:

        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return {
        "payment_id": payment.id,
        "order_id": payment.order_id,
        "transaction_id": payment.transaction_id,
        "amount": float(payment.amount),
        "payment_status": payment.payment_status,
        "created_at": payment.created_at
    }


# =====================================
# RIDER LOCATION UPDATE + WEBSOCKET
# =====================================

@app.post("/api/riders/{rider_id}/location")
async def update_rider_location(
    rider_id: int,
    location: RiderLocationUpdate,
    db: Session = Depends(get_db),
    current_rider: Rider = Depends(get_current_rider)
):

    # Verify logged-in rider
    if rider_id != current_rider.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot update another rider's location"
        )

    rider = current_rider

    try:

        rider.latitude = location.latitude
        rider.longitude = location.longitude
        rider.last_location_update = datetime.now()

        new_location = RiderLocation(
            rider_id=rider_id,
            latitude=location.latitude,
            longitude=location.longitude
        )

        db.add(new_location)

        db.commit()
        db.refresh(new_location)

        accepted_offers = db.query(DispatchOffer).filter(
            DispatchOffer.rider_id == rider_id,
            DispatchOffer.status == "ACCEPTED"
        ).all()

        for offer in accepted_offers:

            await manager.broadcast(
                offer.order_id,
                {
                    "event": "RIDER_LOCATION_UPDATED",
                    "order_id": offer.order_id,
                    "rider_id": rider_id,
                    "rider_name": rider.name,
                    "latitude": float(location.latitude),
                    "longitude": float(location.longitude),
                    "recorded_at": (
                        new_location.recorded_at.isoformat()
                        if new_location.recorded_at
                        else None
                    )
                }
            )

        return {
            "message": "Rider location updated successfully!",
            "rider_id": rider_id,
            "latitude": location.latitude,
            "longitude": location.longitude
        }

    except Exception as error:

        db.rollback()

        print("RIDER LOCATION ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Failed to update rider location"
        )
# =====================================
# ORDER TRACKING WITH ML ETA
# =====================================

@app.get(
    "/api/orders/{order_id}/track",
    response_model=OrderTrackingResponse
)
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_customer: Customer = Depends(get_current_customer)
):

    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:

        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.customer_id != current_customer.id:

        raise HTTPException(
            status_code=403,
            detail="You cannot track this order"
        )

    accepted_offer = db.query(DispatchOffer).filter(
        DispatchOffer.order_id == order_id,
        DispatchOffer.status == "ACCEPTED"
    ).first()

    estimated_time = (
        float(order.estimated_delivery_time_minutes)
        if order.estimated_delivery_time_minutes is not None
        else None
    )

    if not accepted_offer:

        return {
            "order_id": order.id,
            "order_status": order.status,
            "rider_id": None,
            "rider_name": None,
            "latitude": None,
            "longitude": None,
            "estimated_delivery_time_minutes": estimated_time
        }

    rider = db.query(Rider).filter(
        Rider.id == accepted_offer.rider_id
    ).first()

    if not rider:

        raise HTTPException(
            status_code=404,
            detail="Rider not found"
        )

    latest_location = db.query(RiderLocation).filter(
        RiderLocation.rider_id == rider.id
    ).order_by(
        RiderLocation.id.desc()
    ).first()

    return {
        "order_id": order.id,
        "order_status": order.status,
        "rider_id": rider.id,
        "rider_name": rider.name,
        "latitude": latest_location.latitude if latest_location else None,
        "longitude": latest_location.longitude if latest_location else None,
        "estimated_delivery_time_minutes": estimated_time
    }
# =====================================
# GET RIDER DELIVERY OFFERS
# =====================================

@app.get("/api/riders/{rider_id}/offers")
def get_rider_offers(
    rider_id: int,
    db: Session = Depends(get_db),
    current_rider: Rider = Depends(get_current_rider)
):

    # Verify rider identity
    if rider_id != current_rider.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot view another rider's offers"
        )

    # Get pending, non-expired offers
    offers = (
        db.query(DispatchOffer)
        .filter(
            DispatchOffer.rider_id == rider_id,
            DispatchOffer.status == "PENDING",
            DispatchOffer.expires_at > datetime.now()
        )
        .order_by(DispatchOffer.created_at.asc())
        .all()
    )

    return {
        "offers": [
            {
                "offer_id": offer.id,
                "order_id": offer.order_id
            }
            for offer in offers
        ]
    }
# =====================================
# RIDER OFFER ACCEPTANCE
# =====================================

@app.post("/api/riders/{rider_id}/offers/{offer_id}/accept")
def accept_rider_offer(
    rider_id: int,
    offer_id: int,
    db: Session = Depends(get_db),
    current_rider: Rider = Depends(get_current_rider)
):
        # 1. Verify logged-in rider
    if rider_id != current_rider.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot accept another rider's offer"
        )

    try:
        # 2. Lock rider row
        rider = (
            db.query(Rider)
            .filter(Rider.id == rider_id)
            .with_for_update()
            .first()
        )

        if not rider:
            raise HTTPException(
                status_code=404,
                detail="Rider not found"
            )

        # 3. Find and lock offer
        offer = (
            db.query(DispatchOffer)
            .filter(
                DispatchOffer.id == offer_id,
                DispatchOffer.rider_id == rider_id
            )
            .with_for_update()
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Offer not found"
            )

        if offer.status != "PENDING":
            raise HTTPException(
                status_code=400,
                detail="Offer is not available"
            )

        # 4. Check offer expiry
        if offer.expires_at <= datetime.now():
            offer.status = "EXPIRED"
            db.commit()

            raise HTTPException(
                status_code=400,
                detail="Offer has expired"
            )

        # 5. Find and lock order
        order = (
            db.query(Order)
            .filter(Order.id == offer.order_id)
            .with_for_update()
            .first()
        )

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        # 6. Verify order status
        if order.status != "READY_FOR_PICKUP":
            raise HTTPException(
                status_code=400,
                detail="Order is not ready for delivery"
            )

        # 7. Verify payment
        if order.payment_status != "SUCCESS":
            raise HTTPException(
                status_code=400,
                detail="Order payment is not successful"
            )

        # 8. Prevent duplicate order assignment
        already_accepted = (
            db.query(DispatchOffer)
            .filter(
                DispatchOffer.order_id == order.id,
                DispatchOffer.status == "ACCEPTED"
            )
            .first()
        )

        if already_accepted:
            raise HTTPException(
                status_code=400,
                detail="Another rider has already accepted this order"
            )

        # 9. Count reserved delivery slots.
        # Both PENDING and ACCEPTED offers use capacity.

        reserved_delivery_count = (
            db.query(DispatchOffer)
            .join(
                Order,
                DispatchOffer.order_id == Order.id
            )
            .filter(
                DispatchOffer.rider_id == rider.id,
                DispatchOffer.status.in_(
                    ["PENDING", "ACCEPTED"]
                ),
                Order.status.notin_(
                    ["DELIVERED", "CANCELLED"]
                )
            )
            .count()
        )

        # 10. Enforce rider capacity.
        # Current PENDING offer is already included.

        if reserved_delivery_count > rider.capacity:
            raise HTTPException(
                status_code=400,
                detail="Rider has reached maximum delivery capacity"
            )

        offer.status = "ACCEPTED"

        rider.is_available = (
            reserved_delivery_count < rider.capacity
        )
        db.commit()
        db.refresh(offer)

        return {
            "message": "Delivery offer accepted successfully!",
            "offer_id": offer.id,
            "order_id": order.id,
            "rider_id": rider.id,
            "rider_name": rider.name,
            "offer_status": offer.status,
            "reserved_deliveries": reserved_delivery_count,
            "rider_capacity": rider.capacity
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to accept delivery offer"
        )