import time
from datetime import datetime, timedelta

from sqlalchemy import func

from app.database import SessionLocal
from app.smart_rider import select_best_rider

from app.models import (
    DispatchJob,
    DispatchOffer,
    Rider,
    Order
)


# =====================================
# WORKER CONFIGURATION
# =====================================

MAX_RETRY_ATTEMPTS = 10
WORKER_INTERVAL = 5
OFFER_VALIDITY_SECONDS = 30


# =====================================
# PROCESS EXPIRED OFFERS
# =====================================

def process_expired_offers(db, order_id=None):

    now = datetime.now()

    expired_query = (
        db.query(DispatchOffer)
        .filter(
            DispatchOffer.status == "PENDING",
            DispatchOffer.expires_at <= now
        )
    )

    # Process only the requested order when specified.
    if order_id is not None:
        expired_query = expired_query.filter(
            DispatchOffer.order_id == order_id
        )

    expired_offers = expired_query.all()

    for offer in expired_offers:

        offer.status = "EXPIRED"

        job = (
            db.query(DispatchJob)
            .filter(
                DispatchJob.order_id == offer.order_id
            )
            .first()
        )

        if not job:
            continue

        order = (
            db.query(Order)
            .filter(
                Order.id == offer.order_id
            )
            .first()
        )

        if not order or order.status == "CANCELLED":
            job.status = "CANCELLED"
            continue

        active_offer = (
            db.query(DispatchOffer)
            .filter(
                DispatchOffer.order_id == offer.order_id,
                DispatchOffer.status.in_(
                    ["PENDING", "ACCEPTED"]
                ),
                DispatchOffer.id != offer.id
            )
            .first()
        )

        if active_offer:
            continue

        if job.attempts >= MAX_RETRY_ATTEMPTS:

            job.status = "FAILED"

            print(
                f"Order {offer.order_id}: "
                "Maximum attempts reached."
            )

        else:

            job.status = "PENDING"
            job.processed_at = None

            print(
                f"Offer {offer.id} expired. "
                f"Order {offer.order_id} queued again."
            )

    db.commit()


# =====================================
# PROCESS DISPATCH JOBS
# =====================================

def process_dispatch_jobs(order_id=None):

    db = SessionLocal()

    try:

        # 1. Process expired offers.

        process_expired_offers(db, order_id)
        # 2. Get eligible dispatch job.

        job = (
            db.query(DispatchJob)
            .join(
                Order,
                DispatchJob.order_id == Order.id
            )
            .filter(
                                *(
                    [DispatchJob.order_id == order_id]
                    if order_id is not None
                    else []
                ),
                DispatchJob.status.in_(
                    ["PENDING", "WAITING"]
                ),
                Order.payment_status == "SUCCESS",
                Order.status == "READY_FOR_PICKUP"
            )
            .order_by(
                DispatchJob.status.asc(),
                DispatchJob.id.asc()
            )
            .first()
        )

        if not job:
            return

        # 3. Get order.

        order = (
            db.query(Order)
            .filter(
                Order.id == job.order_id
            )
            .first()
        )

        if not order:

            job.status = "FAILED"
            db.commit()

            print("Order not found.")
            return

        # 4. Check cancellation.

        if order.status == "CANCELLED":

            job.status = "CANCELLED"
            db.commit()

            print(
                f"Order {order.id} is cancelled."
            )
            return

        # 5. Check existing active offer.

        existing_offer = (
            db.query(DispatchOffer)
            .filter(
                DispatchOffer.order_id == job.order_id,
                DispatchOffer.status.in_(
                    ["PENDING", "ACCEPTED"]
                )
            )
            .first()
        )

        if existing_offer:

            job.status = "PROCESSED"
            job.processed_at = datetime.now()

            db.commit()
            return

        # 6. Check maximum attempts.

        if job.attempts >= MAX_RETRY_ATTEMPTS:

            job.status = "FAILED"
            db.commit()

            print(
                f"Order {job.order_id}: "
                "Maximum retry attempts reached."
            )

            return

        # 7. Get restaurant.

        restaurant = order.restaurant

        if not restaurant:

            job.status = "FAILED"
            db.commit()

            print("Restaurant not found.")
            return

        # 8. Get available riders.

        available_riders = (
            db.query(Rider)
            .filter(
                Rider.is_available == True
            )
            .all()
        )

        # 9. Count active offers for each rider.

        active_offers = (
            db.query(
                DispatchOffer.rider_id,
                func.count(DispatchOffer.id)
            )
            .join(
                Order,
                DispatchOffer.order_id == Order.id
            )
            .filter(
                DispatchOffer.status.in_(
                    ["PENDING", "ACCEPTED"]
                ),
                Order.status.notin_(
                    ["DELIVERED", "CANCELLED"]
                )
            )
            .group_by(
                DispatchOffer.rider_id
            )
            .all()
        )

        active_offer_counts = {
            rider_id: count
            for rider_id, count in active_offers
        }

        # 10. Find previously offered riders.

        previously_offered_rider_ids = {
            offer.rider_id
            for offer in (
                db.query(DispatchOffer)
                .filter(
                    DispatchOffer.order_id == job.order_id
                )
                .all()
            )
        }

        # 11. Select riders with remaining capacity.

        eligible_riders = [
            rider
            for rider in available_riders
            if active_offer_counts.get(
                rider.id, 0
            ) < rider.capacity
            and rider.id not in previously_offered_rider_ids
        ]

        # 12. Debug information.

        print("\n========== DISPATCH DEBUG ==========")

        print("Order ID:", job.order_id)

        print(
            "Active offer counts:",
            active_offer_counts
        )

        print(
            "Previously offered rider IDs:",
            previously_offered_rider_ids
        )

        print(
            "Available rider IDs:",
            [r.id for r in available_riders]
        )

        print(
            "Eligible rider IDs:",
            [r.id for r in eligible_riders]
        )

        # 13. Get latest offer time for each rider.

        last_offers = (
            db.query(
                DispatchOffer.rider_id,
                func.max(DispatchOffer.created_at)
            )
            .group_by(
                DispatchOffer.rider_id
            )
            .all()
        )

        last_offer_times = {
            rider_id: offer_time
            for rider_id, offer_time in last_offers
        }

        # 14. Select nearest and fairest rider.

        rider = select_best_rider(
            eligible_riders,
            restaurant,
            last_offer_times
        )

        # 15. Check rider availability.

        if not rider:

            job.status = "WAITING"
            job.processed_at = None

            db.commit()

            print(
                f"No new eligible riders for Order "
                f"{job.order_id}. Waiting for riders."
            )

            print("====================================\n")

            return

        # 16. Create new rider offer.

        offer_created_at = datetime.now()

        new_offer = DispatchOffer(
            order_id=job.order_id,
            rider_id=rider.id,
            status="PENDING",
            expires_at=(
                offer_created_at
                + timedelta(
                    seconds=OFFER_VALIDITY_SECONDS
                )
            ),
            created_at=offer_created_at
        )

        db.add(new_offer)

        # 17. Update dispatch job.

        job.status = "PROCESSED"
        job.attempts += 1
        job.processed_at = datetime.now()

        # Save offer and job together.

        db.commit()

        print("\nSMART RIDER SELECTED SUCCESSFULLY!")

        print("Order ID:", job.order_id)
        print("Rider ID:", rider.id)
        print("Rider Name:", rider.name)
        print("Offer ID:", new_offer.id)
        print("Attempt:", job.attempts)

        print(
            f"Offer Validity: {OFFER_VALIDITY_SECONDS} seconds"
        )

        print("====================================\n")

    except Exception as e:

        db.rollback()

        print("Worker Error:", str(e))

    finally:

        db.close()


# =====================================
# WORKER START
# =====================================

if __name__ == "__main__":

    print(
        "Tomato Delivery Smart Dispatch Worker Started!"
    )

    while True:

        process_dispatch_jobs()

        time.sleep(WORKER_INTERVAL)