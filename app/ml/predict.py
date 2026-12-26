import os
import joblib
import pandas as pd


# Load trained ML model

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    BASE_DIR,
    "delivery_time_model.pkl"
)

model = joblib.load(MODEL_PATH)


def predict_delivery_time(distance_km, traffic_level, weather_level):

    input_data = pd.DataFrame(
        [[distance_km, traffic_level, weather_level]],
        columns=[
            "distance_km",
            "traffic_level",
            "weather_level"
        ]
    )

    prediction = model.predict(input_data)

    return round(float(prediction[0]), 2)


# Test prediction

if __name__ == "__main__":

    estimated_time = predict_delivery_time(
        distance_km=5,
        traffic_level=3,
        weather_level=2
    )

    print("DELIVERY TIME PREDICTION")
    print("------------------------")
    print("Distance: 5 KM")
    print("Traffic Level: 3")
    print("Weather Level: 2")
    print("Estimated Delivery Time:", estimated_time, "minutes")