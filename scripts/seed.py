"""Populate sample staff, customers, orders, and buying guides for local exploration."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.customer import CustomerProfile, Order, OrderItem
from app.models.enums import Department, OrderStatus, PaymentType, UserRole
from app.models.guide import GuideArticle
from app.models.user import User


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(User.id).where(User.email == "supervisor@mahdiran.local")):
            print("Seed data already exists.")
            return

        users = [
            User(
                full_name="Sara Mohammadi",
                email="supervisor@mahdiran.local",
                phone="09120000001",
                password_hash=hash_password("Supervisor123!"),
                role=UserRole.SUPERVISOR,
                department=Department.CRM,
            ),
            User(
                full_name="Reza Karimi",
                email="agent@mahdiran.local",
                phone="09120000002",
                password_hash=hash_password("Agent123!"),
                role=UserRole.AGENT,
                department=Department.CRM,
            ),
            User(
                full_name="Omid Rahimi",
                email="sales@mahdiran.local",
                phone="09120000003",
                password_hash=hash_password("Sales123!"),
                role=UserRole.SALES,
                department=Department.SALES,
            ),
            User(
                full_name="Hassan Moradi",
                email="warehouse@mahdiran.local",
                phone="09120000004",
                password_hash=hash_password("Warehouse123!"),
                role=UserRole.WAREHOUSE,
                department=Department.WAREHOUSE,
            ),
            User(
                full_name="Maryam Jafari",
                email="finance@mahdiran.local",
                phone="09120000005",
                password_hash=hash_password("Finance123!"),
                role=UserRole.FINANCE,
                department=Department.FINANCE,
            ),
            User(
                full_name="Ali Hosseini",
                email="customer@mahdiran.local",
                phone="09121112233",
                password_hash=hash_password("Customer123!"),
                role=UserRole.CUSTOMER,
            ),
        ]
        db.add_all(users)
        db.flush()

        customer_user = users[-1]
        supervisor = users[0]

        profile = CustomerProfile(
            user_id=customer_user.id,
            customer_code="CUS-1001",
            full_name=customer_user.full_name,
            phone=customer_user.phone or "09121112233",
            email=customer_user.email,
        )
        db.add(profile)
        db.flush()

        order_1 = Order(
            order_number="ORD-1405-001",
            customer_id=profile.id,
            status=OrderStatus.CONFIRMED,
            payment_type=PaymentType.CASH,
            total_amount=42500000,
            last_shipment_event="Order confirmed and awaiting warehouse packing",
            last_shipment_event_at=datetime.now(timezone.utc) - timedelta(hours=3),
            items=[
                OrderItem(
                    sku="APP-TV-55",
                    product_name="Smart LED TV 55 inch",
                    category_group="home_appliances",
                    quantity=1,
                    unit_price=38000000,
                    return_eligible=True,
                ),
                OrderItem(
                    sku="ACC-CBL-HDMI",
                    product_name="HDMI 2.1 Cable 2m",
                    category_group="accessories",
                    quantity=2,
                    unit_price=2250000,
                    return_eligible=True,
                ),
            ],
        )

        order_2 = Order(
            order_number="ORD-1405-002",
            customer_id=profile.id,
            status=OrderStatus.SHIPPED,
            payment_type=PaymentType.INSTALLMENT,
            total_amount=18500000,
            last_shipment_event="Dispatched to Tehran regional hub - delay reported",
            last_shipment_event_at=datetime.now(timezone.utc) - timedelta(days=2),
            items=[
                OrderItem(
                    sku="APP-MW-28",
                    product_name="Microwave Oven 28L",
                    category_group="kitchen_appliances",
                    quantity=1,
                    unit_price=18500000,
                    return_eligible=True,
                ),
            ],
        )

        guide = GuideArticle(
            slug="return-policy-home-appliances",
            category="returns",
            title="Home Appliances Return Conditions",
            content=(
                "Unopened items can be returned within 7 days. Opened appliances require "
                "warehouse technical inspection before finance processes any refund."
            ),
            owner_id=supervisor.id,
            is_published=True,
        )

        db.add_all([order_1, order_2, guide])
        db.commit()
        print("Seed completed successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
