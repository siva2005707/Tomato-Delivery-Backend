# 🍅 Tomato Delivery Backend

A Python-based food delivery backend built using **FastAPI, MySQL, SQLAlchemy and Machine Learning**.

The system provides customer authentication, order management, intelligent rider assignment, background dispatch processing, real-time rider tracking and delivery-time prediction.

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
- Idempotency key support to prevent duplicate orders

### 3. Smart Rider Assignment
- Calculate distance between customers and riders
- Identify nearby available riders
- Haversine distance calculation

### 4. Background Dispatch Worker
- Process pending delivery jobs
- Send delivery offers to riders
- Handle expired offers
- Retry unsuccessful dispatch attempts

### 5. Real-Time Tracking
- Rider GPS location updates
- Store rider location information
- WebSocket-based tracking updates

### 6. Machine Learning
- Delivery-time prediction
- Scikit-learn model integration
- Trained delivery-time model

### 7. Payment Management
- Create payment records
- Track payment status
- Simulated payment processing

### 8. Automated Testing
- API testing
- Authentication testing
- Order creation testing
- Idempotency testing
- WebSocket testing

## 📁 Project Structure

```text
Tomato-Delivery-Backend/
│
├── app/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── security.py
│   ├── smart_rider.py
│   ├── worker.py
│   └── delivery_time_model.pkl
│
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── rider_simulator.py
├── test_websocket.py
├── websocket_test.py
└── ws_client.py
```

## ⚙️ Installation and Setup

### Step 1: Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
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

To build a practical food delivery backend that combines Python backend development, database management, intelligent rider assignment, asynchronous dispatch processing, real-time communication and machine learning.

## 👨‍💻 Developer

Python Backend Development Project

**Project:** Tomato Delivery Backend