from django.shortcuts import render
# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection
import uuid
from decimal import Decimal


class RecordPaymentView(APIView):
    
    #Create a new payment record
    def post(self, request):
        try:
            order_id = request.data.get('order_id')
            amount = request.data.get('amount')
            currency = request.data.get('currency', 'INR')
            payment_method = request.data.get('payment_method')
            idempotency_key = request.data.get('idempotency_key')
            
            # Validation
            if not all([order_id, amount]):
                return Response(
                    {'error': 'order_id and amount are required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Generate unique payment_id
            payment_id = f"PAY_{uuid.uuid4().hex[:12].upper()}"
            
            with connection.cursor() as cursor:
                # Start transaction
                cursor.execute("BEGIN;")
                
                try:
                    # Check for idempotency - if same idempotency_key exists, return existing payment
                    if idempotency_key:
                        cursor.execute(
                            """
                            SELECT payment_id, order_id, amount, currency, status, payment_method, 
                                   created_at, updated_at
                            FROM payments 
                            WHERE idempotency_key = %s
                            FOR UPDATE;
                            """,
                            [idempotency_key]
                        )
                        existing = cursor.fetchone()
                        if existing:
                            cursor.execute("COMMIT;")
                            return Response({
                                'payment_id': existing[0],
                                'order_id': existing[1],
                                'amount': str(existing[2]),
                                'currency': existing[3],
                                'status': existing[4],
                                'payment_method': existing[5],
                                'created_at': existing[6],
                                'updated_at': existing[7],
                                'message': 'Payment already exists (idempotent request)'
                            }, status=status.HTTP_200_OK)
                    
                    # if order already has a successful payment
                    cursor.execute(
                        """
                        SELECT payment_id 
                        FROM payments 
                        WHERE order_id = %s AND status = 'SUCCESS'
                        FOR UPDATE;
                        """,
                        [order_id]
                    )
                    if cursor.fetchone():
                        cursor.execute("ROLLBACK;")
                        return Response(
                            {'error': 'Order already has a successful payment'},
                            status=status.HTTP_409_CONFLICT
                        )
                    
                    # Insert payment record
                    cursor.execute(
                        """
                        INSERT INTO payments 
                        (payment_id, order_id, amount, currency, status, payment_method, idempotency_key)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING payment_id, order_id, amount, currency, status, payment_method, 
                                  created_at, updated_at;
                        """,
                        [payment_id, order_id, amount, currency, 'PENDING', payment_method, idempotency_key]
                    )
                    
                    result = cursor.fetchone()
                    cursor.execute("COMMIT;")
                    
                    return Response({
                        'payment_id': result[0],
                        'order_id': result[1],
                        'amount': str(result[2]),
                        'currency': result[3],
                        'status': result[4],
                        'payment_method': result[5],
                        'created_at': result[6],
                        'updated_at': result[7],
                        'message': 'Payment recorded successfully'
                    }, status=status.HTTP_201_CREATED)
                    
                except Exception as e:
                    cursor.execute("ROLLBACK;")
                    raise e
                    
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class UpdatePaymentStatusView(APIView):
    """
    PATCH /api/payments/<payment_id>/status/
    Update payment status
    """
    def patch(self, request, payment_id):
        try:
            new_status = request.data.get('status')
            
            # Validation
            allowed_statuses = ['PENDING', 'SUCCESS', 'FAILED', 'REFUNDED']
            if new_status not in allowed_statuses:
                return Response(
                    {'error': f'Invalid status. Allowed: {allowed_statuses}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            with connection.cursor() as cursor:
                cursor.execute("BEGIN;")
                
                try:
                    # Fetch current payment
                    cursor.execute(
                        """
                        SELECT payment_id, status, order_id
                        FROM payments 
                        WHERE payment_id = %s
                        FOR UPDATE;
                        """,
                        [payment_id]
                    )
                    
                    result = cursor.fetchone()
                    if not result:
                        cursor.execute("ROLLBACK;")
                        return Response(
                            {'error': 'Payment not found'},
                            status=status.HTTP_404_NOT_FOUND
                        )
                    
                    current_status = result[1]
                    order_id = result[2]
                    
                    # Validate status transition
                    if current_status == 'SUCCESS' and new_status != 'REFUNDED':
                        cursor.execute("ROLLBACK;")
                        return Response(
                            {'error': 'Cannot change status of successful payment (except to REFUNDED)'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    
                    # If updating to SUCCESS, ensure no other payment for this order is SUCCESS
                    if new_status == 'SUCCESS':
                        cursor.execute(
                            """
                            SELECT payment_id 
                            FROM payments 
                            WHERE order_id = %s AND status = 'SUCCESS' AND payment_id != %s
                            FOR UPDATE;
                            """,
                            [order_id, payment_id]
                        )
                        if cursor.fetchone():
                            cursor.execute("ROLLBACK;")
                            return Response(
                                {'error': 'Another payment for this order is already successful'},
                                status=status.HTTP_409_CONFLICT
                            )
                    
                    # Update status
                    cursor.execute(
                        """
                        UPDATE payments 
                        SET status = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE payment_id = %s
                        RETURNING payment_id, order_id, amount, currency, status, payment_method, 
                                  created_at, updated_at;
                        """,
                        [new_status, payment_id]
                    )
                    
                    updated = cursor.fetchone()
                    cursor.execute("COMMIT;")
                    
                    return Response({
                        'payment_id': updated[0],
                        'order_id': updated[1],
                        'amount': str(updated[2]),
                        'currency': updated[3],
                        'status': updated[4],
                        'payment_method': updated[5],
                        'created_at': updated[6],
                        'updated_at': updated[7],
                        'message': 'Payment status updated successfully'
                    }, status=status.HTTP_200_OK)
                    
                except Exception as e:
                    cursor.execute("ROLLBACK;")
                    raise e
                    
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class FetchPaymentsByOrderView(APIView):
    """
    GET /api/payments/order/<order_id>/
    Fetch all payments for an order
    """
    def get(self, request, order_id):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT payment_id, order_id, amount, currency, status, payment_method, 
                           created_at, updated_at
                    FROM payments 
                    WHERE order_id = %s
                    ORDER BY created_at DESC;
                    """,
                    [order_id]
                )
                
                rows = cursor.fetchall()
                
                payments = []
                for row in rows:
                    payments.append({
                        'payment_id': row[0],
                        'order_id': row[1],
                        'amount': str(row[2]),
                        'currency': row[3],
                        'status': row[4],
                        'payment_method': row[5],
                        'created_at': row[6],
                        'updated_at': row[7]
                    })
                
                return Response({
                    'order_id': order_id,
                    'payments': payments,
                    'count': len(payments)
                }, status=status.HTTP_200_OK)
                
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class RefundPaymentView(APIView):
    """
    POST /api/payments/<payment_id>/refund/
    Refund a payment (Bonus)
    """
    def post(self, request, payment_id):
        try:
            refund_amount = request.data.get('amount')
            reason = request.data.get('reason', '')
            
            if not refund_amount:
                return Response(
                    {'error': 'Refund amount is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            refund_id = f"REF_{uuid.uuid4().hex[:12].upper()}"
            
            with connection.cursor() as cursor:
                cursor.execute("BEGIN;")
                
                try:
                    # Fetch payment with lock
                    cursor.execute(
                        """
                        SELECT payment_id, amount, status
                        FROM payments 
                        WHERE payment_id = %s
                        FOR UPDATE;
                        """,
                        [payment_id]
                    )
                    
                    result = cursor.fetchone()
                    if not result:
                        cursor.execute("ROLLBACK;")
                        return Response(
                            {'error': 'Payment not found'},
                            status=status.HTTP_404_NOT_FOUND
                        )
                    
                    payment_amount = result[1]
                    payment_status = result[2]
                    
                    if payment_status != 'SUCCESS':
                        cursor.execute("ROLLBACK;")
                        return Response(
                            {'error': 'Can only refund successful payments'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    
                    if Decimal(refund_amount) > payment_amount:
                        cursor.execute("ROLLBACK;")
                        return Response(
                            {'error': 'Refund amount cannot exceed payment amount'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                    
                    # Insert refund record
                    cursor.execute(
                        """
                        INSERT INTO refunds 
                        (refund_id, payment_id, amount, status, reason)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING refund_id, payment_id, amount, status, reason, created_at;
                        """,
                        [refund_id, payment_id, refund_amount, 'SUCCESS', reason]
                    )
                    
                    refund = cursor.fetchone()
                    
                    # Update payment status to REFUNDED
                    cursor.execute(
                        """
                        UPDATE payments 
                        SET status = 'REFUNDED', updated_at = CURRENT_TIMESTAMP
                        WHERE payment_id = %s;
                        """,
                        [payment_id]
                    )
                    
                    cursor.execute("COMMIT;")
                    
                    return Response({
                        'refund_id': refund[0],
                        'payment_id': refund[1],
                        'amount': str(refund[2]),
                        'status': refund[3],
                        'reason': refund[4],
                        'created_at': refund[5],
                        'message': 'Refund processed successfully'
                    }, status=status.HTTP_201_CREATED)
                    
                except Exception as e:
                    cursor.execute("ROLLBACK;")
                    raise e
                    
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
