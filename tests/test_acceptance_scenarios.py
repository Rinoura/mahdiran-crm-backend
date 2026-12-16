from datetime import datetime, timedelta, timezone

from app.models.case import Case


def test_scenario_1_presales_consultation_and_lead(client, seeded_actors):
    _, agent_hdr = seeded_actors["agent"]
    _, c1, _ = seeded_actors["customer1"]

    case_res = client.post(
        "/api/v1/cases",
        headers=agent_hdr,
        json={
            "customer_id": c1.id,
            "channel": "phone",
            "category": "presale_inquiry",
            "subject": "Installment inquiry for 55-inch TV",
            "description": "Caller asked about 12-month installment credit rules.",
            "next_action": "Follow up after external credit check",
        },
    )
    assert case_res.status_code == 201
    case_data = case_res.json()
    assert case_data["tracking_code"].startswith("MH-")

    lead_res = client.post(
        "/api/v1/leads",
        headers=agent_hdr,
        json={
            "customer_id": c1.id,
            "case_id": case_data["id"],
            "topic": "Installment TV purchase",
            "product_interest": "Smart LED TV 55",
            "is_installment": True,
            "credit_check_status": "pending_external",
            "next_action": "Call back with credit provider result",
        },
    )
    assert lead_res.status_code == 201
    assert lead_res.json()["credit_check_status"] == "pending_external"


def test_scenario_2_cancellation_before_and_after_shipping(client, seeded_actors):
    _, _, c1_hdr = seeded_actors["customer1"]
    _, sales_hdr = seeded_actors["sales"]
    order_confirmed = seeded_actors["order_confirmed"]
    order_shipped = seeded_actors["order_shipped"]

    # Case 2A: Pre-shipment cancellation -> submitted -> sales approves
    c_res = client.post(
        "/api/v1/cases",
        headers=c1_hdr,
        json={
            "order_id": order_confirmed.id,
            "channel": "web",
            "category": "cancellation",
            "subject": "Cancel confirmed order",
            "description": "Ordered wrong voltage model by mistake.",
        },
    )
    assert c_res.status_code == 201
    cancel_res = client.post(
        "/api/v1/after-sales/cancellations",
        headers=c1_hdr,
        json={
            "case_id": c_res.json()["id"],
            "order_id": order_confirmed.id,
            "reason": "Need to switch model before packing",
        },
    )
    assert cancel_res.status_code == 201
    assert cancel_res.json()["crm_status"] == "submitted"

    dec_res = client.patch(
        f"/api/v1/after-sales/cancellations/{cancel_res.json()['id']}/decision",
        headers=sales_hdr,
        json={"approved": True, "sales_decision_note": "Order halted before packing"},
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["crm_status"] == "approved_by_sales"

    # Case 2B: Shipped order cancellation -> stays under_review_shipped (no premature cancel)
    c2_res = client.post(
        "/api/v1/cases",
        headers=c1_hdr,
        json={
            "order_id": order_shipped.id,
            "channel": "web",
            "category": "cancellation",
            "subject": "Cancel shipped order",
            "description": "Want to cancel even though it was shipped.",
        },
    )
    cancel_shipped = client.post(
        "/api/v1/after-sales/cancellations",
        headers=c1_hdr,
        json={
            "case_id": c2_res.json()["id"],
            "order_id": order_shipped.id,
            "reason": "Changed my mind after dispatch",
        },
    )
    assert cancel_shipped.status_code == 201
    assert cancel_shipped.json()["crm_status"] == "under_review_shipped"


def test_scenario_3_partial_item_return_and_independent_statuses(client, seeded_actors):
    _, _, c1_hdr = seeded_actors["customer1"]
    _, agent_hdr = seeded_actors["agent"]
    _, wh_hdr = seeded_actors["warehouse"]
    _, fin_hdr = seeded_actors["finance"]
    order_confirmed = seeded_actors["order_confirmed"]

    # Order has 2 items; return only the first item (partial return)
    target_item = order_confirmed.items[0]

    case_res = client.post(
        "/api/v1/cases",
        headers=c1_hdr,
        json={
            "order_id": order_confirmed.id,
            "channel": "web",
            "category": "return_request",
            "subject": "Return damaged espresso machine only",
            "description": "Grinder is fine, only espresso machine arrived dented.",
        },
    )
    ret_res = client.post(
        "/api/v1/after-sales/returns",
        headers=c1_hdr,
        json={
            "case_id": case_res.json()["id"],
            "order_id": order_confirmed.id,
            "items": [
                {
                    "order_item_id": target_item.id,
                    "quantity": 1,
                    "reason": "Dented body on arrival",
                    "evidence_ref": "uploads/case-photo-1.jpg",
                    "category_policy_checked": True,
                }
            ],
        },
    )
    assert ret_res.status_code == 201
    ret_data = ret_res.json()
    assert len(ret_data["items"]) == 1
    assert ret_data["request_status"] == "submitted"
    assert ret_data["warehouse_inspection_status"] == "pending"
    assert ret_data["refund_status"] == "not_started"

    # Step 1: CRM approves return request (warehouse & refund remain unchanged)
    appr = client.patch(
        f"/api/v1/after-sales/returns/{ret_data['id']}/approval",
        headers=agent_hdr,
        json={"request_status": "approved"},
    )
    assert appr.status_code == 200
    assert appr.json()["warehouse_inspection_status"] == "pending"
    assert appr.json()["refund_status"] == "not_started"

    # Step 2: Warehouse inspects and passes -> refund moves to pending_finance
    wh = client.patch(
        f"/api/v1/after-sales/returns/{ret_data['id']}/warehouse",
        headers=wh_hdr,
        json={
            "warehouse_inspection_status": "inspected_passed",
            "warehouse_note": "Dent confirmed, serial verified",
        },
    )
    assert wh.status_code == 200
    assert wh.json()["warehouse_inspection_status"] == "inspected_passed"
    assert wh.json()["refund_status"] == "pending_finance"

    # Step 3: Finance completes cash refund
    fin = client.patch(
        f"/api/v1/after-sales/returns/{ret_data['id']}/refund",
        headers=fin_hdr,
        json={"refund_status": "refunded_cash", "refund_note": "Bank ref 994821"},
    )
    assert fin.status_code == 200
    assert fin.json()["refund_status"] == "refunded_cash"


def test_scenario_4_overdue_delivery_complaint_and_rbac_isolation(client, db_session, seeded_actors):
    _, _, c1_hdr = seeded_actors["customer1"]
    _, _, c2_hdr = seeded_actors["customer2"]
    _, agent_hdr = seeded_actors["agent"]
    _, sup_hdr = seeded_actors["supervisor"]
    order_shipped = seeded_actors["order_shipped"]

    case_res = client.post(
        "/api/v1/cases",
        headers=c1_hdr,
        json={
            "order_id": order_shipped.id,
            "channel": "web",
            "category": "delivery_complaint",
            "priority": "urgent",
            "subject": "Shipment delayed 48 hours",
            "description": "Package has not moved since central hub scan.",
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    # Agent writes an internal note and a public reply
    client.post(
        f"/api/v1/cases/{case_id}/interactions",
        headers=agent_hdr,
        json={
            "visibility": "internal_note",
            "interaction_type": "message",
            "body": "Internal escalation note: courier missed dispatch window.",
        },
    )
    client.post(
        f"/api/v1/cases/{case_id}/interactions",
        headers=agent_hdr,
        json={
            "visibility": "public_customer",
            "interaction_type": "message",
            "body": "We escalated your shipment with logistics and will update you shortly.",
        },
    )

    # Customer 1 sees shipment event and public message, NEVER the internal note
    detail_c1 = client.get(f"/api/v1/cases/{case_id}", headers=c1_hdr)
    assert detail_c1.status_code == 200
    body_c1 = detail_c1.json()
    assert body_c1["last_shipment_event"] == "Delayed at central hub"
    assert len(body_c1["interactions"]) == 1
    assert body_c1["interactions"][0]["visibility"] == "public_customer"

    # Customer 2 cannot view Customer 1's case (CRM-10)
    detail_c2 = client.get(f"/api/v1/cases/{case_id}", headers=c2_hdr)
    assert detail_c2.status_code == 403

    # Backdate created_at by 5 days so SLA working-hours breach is guaranteed
    case_row = db_session.get(Case, case_id)
    case_row.created_at = datetime.now(timezone.utc) - timedelta(days=5)
    db_session.commit()

    # Supervisor sees overdue alert in SLA queue
    overdue_res = client.get("/api/v1/reports/overdue", headers=sup_hdr)
    assert overdue_res.status_code == 200
    overdue_ids = [item["case_id"] for item in overdue_res.json()]
    assert case_id in overdue_ids

    # Non-supervisor cannot access management reports
    forbidden_rep = client.get("/api/v1/reports/summary", headers=c1_hdr)
    assert forbidden_rep.status_code == 403
