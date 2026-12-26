from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.ml.predict import predict_delivery_time


router = APIRouter(
    prefix="/api/ml",
    tags=["Machine Learning"]
)


class DeliveryPredictionRequest(BaseModel):

    distance_km: float = Field(gt=0, le=100)
    traffic_level: int = Field(ge=1, le=5)
    weather_level: int = Field(ge=1, le=3)


@router.post("/predict-delivery-time")
def predict_delivery(request: DeliveryPredictionRequest):

    try:
        estimated_time = predict_delivery_time(
            distance_km=request.distance_km,
            traffic_level=request.traffic_level,
            weather_level=request.weather_level
        )

        return {
            "message": "Delivery time predicted successfully",
            "distance_km": request.distance_km,
            "traffic_level": request.traffic_level,
            "weather_level": request.weather_level,
            "estimated_delivery_time_minutes": estimated_time,
            "model": "Random Forest Regressor"
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="ML prediction failed"
        )
        app.include_router(ml_router)