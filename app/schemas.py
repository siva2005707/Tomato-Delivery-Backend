from pydantic import BaseModel, Field, EmailStr, ConfigDict
from decimal import Decimal
from typing import Literal


# =====================================
# CUSTOMER SCHEMAS
# =====================================

class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8)


class CustomerResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    phone: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CustomerLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


# =====================================
# ORDER SCHEMAS
# =====================================

class OrderCreate(BaseModel):
    restaurant_id: int
    total: Decimal = Field(gt=0)
    delivery_lat: Decimal = Field(ge=-90, le=90)
    delivery_lng: Decimal = Field(ge=-180, le=180)


class OrderResponse(BaseModel):
    id: int
    customer_id: int
    restaurant_id: int
    total: Decimal
    status: str
    estimated_delivery_time_minutes: float | None = None

    model_config = ConfigDict(from_attributes=True)


# =====================================
# ORDER TRACKING RESPONSE
# =====================================

class OrderTrackingResponse(BaseModel):
    order_id: int
    order_status: str
    rider_id: int | None = None
    rider_name: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    estimated_delivery_time_minutes: float | None = None


# =====================================
# ORDER STATUS UPDATE SCHEMA
# =====================================

class OrderStatusUpdate(BaseModel):
    status: Literal[
        "CONFIRMED",
        "PREPARING",
        "READY_FOR_PICKUP",
        "PICKED_UP",
        "DELIVERED",
        "CANCELLED"
    ]


# =====================================
# RIDER LOCATION SCHEMA
# =====================================

class RiderLocationUpdate(BaseModel):
    latitude: Decimal = Field(ge=-90, le=90)
    longitude: Decimal = Field(ge=-180, le=180)
# =====================================
# RIDER REGISTRATION SCHEMA
# =====================================

class RiderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8)
    capacity: int = Field(default=2, ge=1, le=10)


# =====================================
# RIDER LOGIN SCHEMA
# =====================================

class RiderLogin(BaseModel):
    phone: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8)
# =====================================
# EVALUATOR ACTORS SCHEMA
# =====================================

class EvalNear(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class EvalActorsRequest(BaseModel):
    riders: int = Field(ge=0, le=100)
    restaurants: int = Field(ge=0, le=100)
    customers: int = Field(ge=0, le=100)
    near: EvalNear
    rider_capacity: int = Field(default=2, ge=1, le=10)

# =====================================
# AI CUSTOMER SUPPORT SCHEMA
# =====================================

class SupportAskRequest(BaseModel):
    order_id: int = Field(gt=0)
    question: str = Field(min_length=3, max_length=1000)
# =====================================
# RESTAURANT SCHEMAS
# =====================================

class RestaurantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    address: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)


class RestaurantUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    address: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)


class RestaurantResponse(BaseModel):
    id: int
    name: str
    email: str
    address: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None

    model_config = ConfigDict(from_attributes=True)