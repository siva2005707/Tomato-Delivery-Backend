import os
import joblib
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error


# =====================================
# 1. SAMPLE TRAINING DATA
# =====================================

data = {
    "distance_km": [
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
        2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
        1, 3, 5, 7, 9, 11, 12, 4, 6, 8
    ],

    "traffic_level": [
        1, 1, 2, 2, 3, 3, 2, 3, 3, 4,
        1, 2, 2, 3, 3, 4, 2, 3, 4, 4,
        1, 2, 3, 3, 4, 4, 5, 2, 3, 4
    ],

    "weather_level": [
        1, 1, 1, 2, 1, 2, 1, 2, 3, 2,
        1, 2, 1, 2, 2, 3, 1, 2, 3, 2,
        1, 1, 2, 2, 3, 2, 3, 1, 2, 3
    ],

    "delivery_time_minutes": [
        10, 15, 20, 28, 30, 40, 35, 45, 55, 60,
        14, 22, 25, 35, 38, 50, 32, 48, 58, 65,
        9, 19, 32, 39, 56, 62, 70, 24, 36, 50
    ]
}


df = pd.DataFrame(data)


# =====================================
# 2. SEPARATE INPUT AND OUTPUT
# =====================================

X = df[
    ["distance_km", "traffic_level", "weather_level"]
]

y = df["delivery_time_minutes"]


# =====================================
# 3. SPLIT TRAINING AND TEST DATA
# =====================================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)


# =====================================
# 4. TRAIN MACHINE LEARNING MODEL
# =====================================

model = RandomForestRegressor(
    n_estimators=100,
    random_state=42
)

model.fit(X_train, y_train)


# =====================================
# 5. EVALUATE MODEL
# =====================================

predictions = model.predict(X_test)

mae = mean_absolute_error(y_test, predictions)

print("MODEL TRAINED SUCCESSFULLY!")
print("Mean Absolute Error:", round(mae, 2), "minutes")


# =====================================
# 6. SAVE TRAINED MODEL
# =====================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

model_path = os.path.join(BASE_DIR, "delivery_time_model.pkl")

joblib.dump(model, model_path)

print("MODEL SAVED SUCCESSFULLY!")
print("Model location:", model_path)