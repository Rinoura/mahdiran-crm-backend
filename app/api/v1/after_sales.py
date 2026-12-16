from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.after_sales import CancellationRequest, ReturnRequest
from app.models.case import Case
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.after_sales import (
    CancellationCreateRequest,
    CancellationDecisionRequest,
    CancellationOut,
    RefundStatusUpdate,
    ReturnApprovalUpdate,
    ReturnCreateRequest,
    ReturnOut,
    WarehouseInspectionUpdate,
)
from app.services.after_sales_service import (
    decide_cancellation,
    submit_cancellation,
    submit_return_request,
    update_refund_status,
    update_return_approval,
    update_warehouse_inspection,
)
from app.services.case_service import ensure_case_access

router = APIRouter(prefix="/after-sales", tags=["Cancellations & Returns (CRM-05, CRM-06)"])


@router.post("/cancellations", response_model=CancellationOut, status_code=status.HTTP_201_CREATED)
def create_cancellation(
    payload: CancellationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CancellationRequest:
    return submit_cancellation(db, payload, current_user)


@router.patch("/cancellations/{req_id}/decision", response_model=CancellationOut)
def sales_cancellation_decision(
    req_id: int,
    payload: CancellationDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SALES, UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> CancellationRequest:
    req = db.get(CancellationRequest, req_id)
    if not req:
        raise HTTPException(status_code=404, detail="Cancellation request not found")
    return decide_cancellation(db, req, payload, current_user)


@router.post("/returns", response_model=ReturnOut, status_code=status.HTTP_201_CREATED)
def create_return(
    payload: ReturnCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReturnRequest:
    return submit_return_request(db, payload, current_user)


@router.get("/returns/{return_id}", response_model=ReturnOut)
def get_return(
    return_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReturnRequest:
    ret = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items))
        .where(ReturnRequest.id == return_id)
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    case = db.get(Case, ret.case_id)
    if case:
        ensure_case_access(db, case, current_user)
    return ret


@router.patch("/returns/{return_id}/approval", response_model=ReturnOut)
def approve_or_reject_return(
    return_id: int,
    payload: ReturnApprovalUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.AGENT, UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> ReturnRequest:
    ret = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items))
        .where(ReturnRequest.id == return_id)
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    return update_return_approval(db, ret, payload, current_user)


@router.patch("/returns/{return_id}/warehouse", response_model=ReturnOut)
def warehouse_inspect_return(
    return_id: int,
    payload: WarehouseInspectionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.WAREHOUSE, UserRole.LOGISTICS, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
) -> ReturnRequest:
    ret = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items))
        .where(ReturnRequest.id == return_id)
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    return update_warehouse_inspection(db, ret, payload, current_user)


@router.patch("/returns/{return_id}/refund", response_model=ReturnOut)
def finance_update_refund(
    return_id: int,
    payload: RefundStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.FINANCE, UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> ReturnRequest:
    ret = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items))
        .where(ReturnRequest.id == return_id)
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return request not found")
    return update_refund_status(db, ret, payload, current_user)
