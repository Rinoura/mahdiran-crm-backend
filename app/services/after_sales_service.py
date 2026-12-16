from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.after_sales import CancellationRequest, ReturnItem, ReturnRequest
from app.models.case import Case, CaseReferral
from app.models.customer import Order, OrderItem
from app.models.enums import (
    CancellationStatus,
    CaseStatus,
    Department,
    OrderStatus,
    RefundStatus,
    ReturnApprovalStatus,
    WarehouseInspectionStatus,
)
from app.models.user import User
from app.schemas.after_sales import (
    CancellationCreateRequest,
    CancellationDecisionRequest,
    RefundStatusUpdate,
    ReturnApprovalUpdate,
    ReturnCreateRequest,
    WarehouseInspectionUpdate,
)
from app.services.audit import write_audit_log
from app.services.case_service import ensure_case_access


def submit_cancellation(
    db: Session,
    payload: CancellationCreateRequest,
    current_user: User,
) -> CancellationRequest:
    case = db.get(Case, payload.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ensure_case_access(db, case, current_user)

    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.customer_id != case.customer_id:
        raise HTTPException(status_code=400, detail="Order does not match the case customer")
    if order.status == OrderStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Order is already cancelled")

    # PRD CRM-05: if already shipped/delivered, keep in review and never confirm cancellation early
    if order.status in (OrderStatus.SHIPPED, OrderStatus.DELIVERED):
        initial_status = CancellationStatus.UNDER_REVIEW_SHIPPED
    else:
        initial_status = CancellationStatus.SUBMITTED

    req = CancellationRequest(
        case_id=case.id,
        order_id=order.id,
        reason=payload.reason,
        order_status_at_request=order.status,
        crm_status=initial_status,
    )
    db.add(req)

    # Auto-refer to sales as the authoritative owner for order cancellation
    case.order_id = order.id
    case.current_department = Department.SALES
    case.status = CaseStatus.WAITING_DEPARTMENT
    db.add(
        CaseReferral(
            case_id=case.id,
            from_department=Department.CRM,
            to_department=Department.SALES,
            referred_by_id=current_user.id,
            reason="Order cancellation review",
            task_summary=f"Order {order.order_number} ({order.status.value}) cancellation requested.",
        )
    )
    db.flush()

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="cancellation_request",
        entity_id=req.id,
        action="submitted",
        new_value=initial_status.value,
    )
    db.commit()
    db.refresh(req)
    return req


def decide_cancellation(
    db: Session,
    req: CancellationRequest,
    payload: CancellationDecisionRequest,
    current_user: User,
) -> CancellationRequest:
    old_status = req.crm_status.value
    req.crm_status = (
        CancellationStatus.APPROVED_BY_SALES
        if payload.approved
        else CancellationStatus.REJECTED_BY_SALES
    )
    req.sales_decision_note = payload.sales_decision_note
    req.decided_by_id = current_user.id

    order = db.get(Order, req.order_id)
    if payload.approved and order and order.status not in (OrderStatus.SHIPPED, OrderStatus.DELIVERED):
        order.status = OrderStatus.CANCELLED

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="cancellation_request",
        entity_id=req.id,
        action="sales_decision",
        old_value=old_status,
        new_value=req.crm_status.value,
    )
    db.commit()
    db.refresh(req)
    return req


def submit_return_request(
    db: Session,
    payload: ReturnCreateRequest,
    current_user: User,
) -> ReturnRequest:
    case = db.get(Case, payload.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ensure_case_access(db, case, current_user)

    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.customer_id != case.customer_id:
        raise HTTPException(status_code=400, detail="Order does not match the case customer")

    validated_items: list[ReturnItem] = []
    for item_in in payload.items:
        order_item = db.get(OrderItem, item_in.order_item_id)
        if not order_item or order_item.order_id != order.id:
            raise HTTPException(status_code=404, detail=f"Order item {item_in.order_item_id} not found on order")
        if not order_item.return_eligible:
            raise HTTPException(
                status_code=400,
                detail=f"Item '{order_item.product_name}' is not eligible for return under category policy",
            )
        if item_in.quantity > order_item.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Return quantity exceeds purchased quantity for item {order_item.id}",
            )
        validated_items.append(
            ReturnItem(
                order_item_id=order_item.id,
                quantity=item_in.quantity,
                reason=item_in.reason,
                evidence_ref=item_in.evidence_ref,
                category_policy_checked=item_in.category_policy_checked,
            )
        )

    ret = ReturnRequest(
        case_id=case.id,
        order_id=order.id,
        request_status=ReturnApprovalStatus.SUBMITTED,
        warehouse_inspection_status=WarehouseInspectionStatus.PENDING,
        refund_status=RefundStatus.NOT_STARTED,
        items=validated_items,
    )
    db.add(ret)
    case.order_id = order.id
    db.flush()

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="return_request",
        entity_id=ret.id,
        action="submitted",
        new_value=f"items={[i.order_item_id for i in validated_items]}",
    )
    db.commit()
    db.refresh(ret)
    return ret


def update_return_approval(
    db: Session,
    ret: ReturnRequest,
    payload: ReturnApprovalUpdate,
    current_user: User,
) -> ReturnRequest:
    old_val = ret.request_status.value
    ret.request_status = payload.request_status
    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="return_request",
        entity_id=ret.id,
        action="approval_updated",
        old_value=old_val,
        new_value=payload.request_status.value,
    )
    db.commit()
    db.refresh(ret)
    return ret


def update_warehouse_inspection(
    db: Session,
    ret: ReturnRequest,
    payload: WarehouseInspectionUpdate,
    current_user: User,
) -> ReturnRequest:
    old_val = ret.warehouse_inspection_status.value
    ret.warehouse_inspection_status = payload.warehouse_inspection_status
    ret.warehouse_note = payload.warehouse_note

    if (
        payload.warehouse_inspection_status == WarehouseInspectionStatus.INSPECTED_PASSED
        and ret.refund_status == RefundStatus.NOT_STARTED
    ):
        ret.refund_status = RefundStatus.PENDING_FINANCE

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="return_request",
        entity_id=ret.id,
        action="warehouse_inspection_updated",
        old_value=old_val,
        new_value=payload.warehouse_inspection_status.value,
    )
    db.commit()
    db.refresh(ret)
    return ret


def update_refund_status(
    db: Session,
    ret: ReturnRequest,
    payload: RefundStatusUpdate,
    current_user: User,
) -> ReturnRequest:
    old_val = ret.refund_status.value
    ret.refund_status = payload.refund_status
    ret.refund_note = payload.refund_note

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="return_request",
        entity_id=ret.id,
        action="refund_status_updated",
        old_value=old_val,
        new_value=payload.refund_status.value,
    )
    db.commit()
    db.refresh(ret)
    return ret
