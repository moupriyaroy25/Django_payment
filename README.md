# Payment Gateway Module

A Django REST API for payment processing using PostgreSQL with raw SQL queries.

## Tech Stack

- Python 3.9+
- Django 4.2
- Django REST Framework
- PostgreSQL

## Setup Instructions

### 1. Clone Repository
```bash
git clone https://github.com/moupriyaroy25/Django_payment.git
cd Django_payment
```

### 2. Create Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Database Configuration

Create PostgreSQL database:
```sql
CREATE DATABASE payment_db;
```

Update `payment_gateway/settings.py` with your database credentials:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'payment_db',
        'USER': 'your_user',
        'PASSWORD': 'your_password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

### 5. Create Tables
```bash
python setup_db.py
```

### 6. Run Server
```bash
python manage.py runserver
```

Server runs at: http://127.0.0.1:8000/

## API Endpoints

### Record Payment
```
POST /api/payments/
```

Request:
```json
{
  "order_id": "ORD123",
  "amount": 1000.00,
  "currency": "INR",
  "payment_method": "UPI",
  "idempotency_key": "unique-key-123"
}
```

### Update Payment Status
```
PATCH /api/payments/{payment_id}/status/
```

Request:
```json
{
  "status": "SUCCESS"
}
```

### Fetch Payments by Order
```
GET /api/payments/order/{order_id}/
```

### Refund Payment
```
POST /api/payments/{payment_id}/refund/
```

Request:
```json
{
  "amount": 1000.00,
  "reason": "Customer requested refund"
}
```

## Sample curl Requests

**Record Payment:**
```bash
curl -X POST http://127.0.0.1:8000/api/payments/ \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "ORD123",
    "amount": 1000.00,
    "currency": "INR",
    "payment_method": "UPI",
    "idempotency_key": "unique-key-123"
  }'
```

**Update Status:**
```bash
curl -X PATCH http://127.0.0.1:8000/api/payments/PAY_XXXXXXXXXXXX/status/ \
  -H "Content-Type: application/json" \
  -d '{"status": "SUCCESS"}'
```

**Fetch Payments:**
```bash
curl -X GET http://127.0.0.1:8000/api/payments/order/ORD123/
```

**Refund Payment:**
```bash
curl -X POST http://127.0.0.1:8000/api/payments/PAY_XXXXXXXXXXXX/refund/ \
  -H "Content-Type: application/json" \
  -d '{"amount": 1000.00, "reason": "Customer requested refund"}'
```

## Database Schema

### Payments Table

- payment_id (VARCHAR, UNIQUE, NOT NULL)
- order_id (VARCHAR, NOT NULL)
- amount (DECIMAL)
- currency (VARCHAR, DEFAULT 'INR')
- status (VARCHAR, CHECK: PENDING/SUCCESS/FAILED/REFUNDED)
- payment_method (VARCHAR)
- idempotency_key (VARCHAR, UNIQUE)
- created_at (TIMESTAMP)
- updated_at (TIMESTAMP)

### Refunds Table

- refund_id (VARCHAR, UNIQUE, NOT NULL)
- payment_id (VARCHAR, FOREIGN KEY)
- amount (DECIMAL)
- status (VARCHAR)
- reason (TEXT)
- created_at (TIMESTAMP)

## Key Features

- Raw SQL implementation (no ORM)
- Idempotency handling
- Duplicate order prevention
- Transaction management with row-level locking
- Proper error handling

## Assumptions

1. Default currency is INR
2. Payment IDs are auto-generated (format: PAY_XXXXXXXXXXXX)
3. Refund IDs are auto-generated (format: REF_XXXXXXXXXXXX)
4. Only one successful payment allowed per order
5. Only successful payments can be refunded
6. Refund amount cannot exceed payment amount
7. All timestamps in UTC

## Author

Moupriya Roy