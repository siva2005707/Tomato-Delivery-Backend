# 🍅 Tomato Delivery Backend

A Python-based food delivery backend built using **FastAPI, MySQL, SQLAlchemy and Machine Learning**.

The system provides customer authentication, order management, intelligent rider assignment, background dispatch processing, real-time rider tracking, delivery-time prediction and customer support.

## 🚀 Technologies Used

- Python
- FastAPI
- MySQL
- SQLAlchemy
- Pydantic
- JWT Authentication
- Argon2 Password Hashing
- WebSockets
- Scikit-learn
- NumPy and Pandas
- Pytest

## ✨ Key Features

### 1. Customer Management
- Customer registration
- Secure password hashing
- Customer login
- JWT authentication
- Protected customer profile

### 2. Order Management
- Create delivery orders
- View order details
- Update order status
- Customer order cancellation
- Idempotency key support to prevent duplicate orders

### 3. Smart Rider Assignment
- Calculate distance between customers and riders
- Identify nearby available riders
- Haversine distance calculation
- Rider capacity handling

### 4. Background Dispatch Worker
- Process pending delivery jobs
- Send delivery offers to riders
- Handle expired offers
- Retry unsuccessful dispatch attempts

### 5. Real-Time Tracking
- Rider GPS location updates
- Store rider location information
- WebSocket-based tracking updates
- Customer authentication and order ownership validation

### 6. Machine Learning – Delivery Time Prediction
- Integrated a trained Random Forest Regressor using Scikit-learn.
- Predicts estimated delivery time based on delivery distance, traffic level and weather level.
- Uses a trained machine learning model for ETA prediction.
- API endpoint: `POST /api/ml/predict-delivery-time`
- Helps estimate delivery time more intelligently.

### 7. Payment Management
- Create payment records
- Track payment status
- Simulated payment webhook
- HMAC-SHA256 signature verification
- Duplicate webhook event protection

### 8. Customer Support
- Rule-based customer support endpoint
- Order status information
- Payment status information
- Delivery-time information
- Rider tracking information

### 9. Automated Testing
- API testing
- Authentication testing
- Order creation testing
- Idempotency testing
- Customer support testing
- WebSocket testing

## 📁 Project Structure

```text
Tomato-Delivery-Backend/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── security.py
│   ├── smart_rider.py
│   ├── worker.py
│   │
│   └── ml/
│       ├── predict.py
│       ├── routes.py
│       ├── train_model.py
│       └── delivery_time_model.pkl
│
├── docs/
├── scripts/
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── rider_simulator.py
└── ws_client.py
```

## ⚙️ Installation and Setup

### Step 1: Clone the repository

```bash
git clone https://github.com/siva2005707/Tomato-Delivery-Backend.git
cd Tomato-Delivery-Backend
```

### Step 2: Create a virtual environment

```bash
py -m venv venv
```

### Step 3: Activate the environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```bash
py -m pip install -r requirements.txt
```

### Step 5: Configure environment variables

Create a `.env` file in the project root.

Use `.env.example` as a reference and provide your own MySQL credentials and security keys.

Never upload your real `.env` file or database passwords to GitHub.

### Step 6: Start the FastAPI server

```bash
uvicorn app.main:app --reload
```

The application runs at:

```text
http://127.0.0.1:8000
```

### Step 7: Start the dispatch worker

Open another PowerShell terminal, activate the virtual environment and run:

```bash
py -m app.worker
```

## 📖 API Documentation

FastAPI provides interactive Swagger documentation.

Open:

```text
http://127.0.0.1:8000/docs
```

## 🧪 Running Tests

Run the automated test suite:

```bash
py -m pytest -v
```

## 🎯 Project Objective

To build a practical food delivery backend that combines Python backend development, database management, intelligent rider assignment, asynchronous dispatch processing, real-time communication, customer support and machine learning.

## 🤖 AI-Assisted Development

AI tools were used during the development process to assist with:
- Understanding backend concepts and architecture.
- Code development and debugging.
- Identifying and resolving errors.
- Improving API implementation and testing.
- Documentation and problem-solving.

The project also integrates a Scikit-learn Random Forest Regressor for machine learning-based delivery-time prediction.

## 👨‍💻 Developer

Python Backend Development Project

**Project:** Tomato Delivery Backend