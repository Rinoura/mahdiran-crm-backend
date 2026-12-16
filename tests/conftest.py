import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.customer import CustomerProfile, Order, OrderItem
from app.models.enums import Department, OrderStatus, PaymentType, UserRole
from app.models.user import User


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded_actors(db_session):
    def make_user(name, email, role, dept=None, phone="09120000000"):
        u = User(
            full_name=name,
            email=email,
            phone=phone,
            password_hash=hash_password("Pass1234!"),
            role=role,
            department=dept,
        )
        db_session.add(u)
        db_session.flush()
        return u

    supervisor = make_user("Supervisor", "sup@test.ir", UserRole.SUPERVISOR, Department.CRM)
    agent = make_user("CRM Agent", "agent@test.ir", UserRole.AGENT, Department.CRM)
    sales = make_user("Sales Rep", "sales@test.ir", UserRole.SALES, Department.SALES)
    warehouse = make_user("Warehouse", "wh@test.ir", UserRole.WAREHOUSE, Department.WAREHOUSE)
    finance = make_user("Finance", "fin@test.ir", UserRole.FINANCE, Department.FINANCE)
    cust1_user = make_user("Customer One", "c1@test.ir", UserRole.CUSTOMER, phone="09121111111")
    cust2_user = make_user("Customer Two", "c2@test.ir", UserRole.CUSTOMER, phone="09122222222")

    c1 = CustomerProfile(
        user_id=cust1_user.id,
        customer_code="CUS-001",
        full_name="Customer One",
        phone="09121111111",
        email="c1@test.ir",
    )
    c2 = CustomerProfile(
        user_id=cust2_user.id,
        customer_code="CUS-002",
        full_name="Customer Two",
        phone="09122222222",
        email="c2@test.ir",
    )
    db_session.add_all([c1, c2])
    db_session.flush()

    order_confirmed = Order(
        order_number="ORD-CONF-01",
        customer_id=c1.id,
        status=OrderStatus.CONFIRMED,
        payment_type=PaymentType.CASH,
        total_amount=20000000,
        last_shipment_event="Confirmed in system",
        items=[
            OrderItem(
                sku="SKU-A",
                product_name="Espresso Machine",
                category_group="kitchen",
                quantity=1,
                unit_price=15000000,
                return_eligible=True,
            ),
            OrderItem(
                sku="SKU-B",
                product_name="Coffee Grinder",
                category_group="kitchen",
                quantity=1,
                unit_price=5000000,
                return_eligible=True,
            ),
        ],
    )
    order_shipped = Order(
        order_number="ORD-SHIP-02",
        customer_id=c1.id,
        status=OrderStatus.SHIPPED,
        payment_type=PaymentType.INSTALLMENT,
        total_amount=12000000,
        last_shipment_event="Delayed at central hub",
        items=[
            OrderItem(
                sku="SKU-C",
                product_name="Vacuum Cleaner",
                category_group="appliances",
                quantity=1,
                unit_price=12000000,
                return_eligible=True,
            ),
        ],
    )
    db_session.add_all([order_confirmed, order_shipped])
    db_session.commit()

    def auth_header(user: User) -> dict[str, str]:
        token = create_access_token(str(user.id), user.role.value)
        return {"Authorization": f"Bearer {token}"}

    return {
        "supervisor": (supervisor, auth_header(supervisor)),
        "agent": (agent, auth_header(agent)),
        "sales": (sales, auth_header(sales)),
        "warehouse": (warehouse, auth_header(warehouse)),
        "finance": (finance, auth_header(finance)),
        "customer1": (cust1_user, c1, auth_header(cust1_user)),
        "customer2": (cust2_user, c2, auth_header(cust2_user)),
        "order_confirmed": order_confirmed,
        "order_shipped": order_shipped,
    }
