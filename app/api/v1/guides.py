from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import cache
from app.core.database import get_db
from app.core.deps import require_roles
from app.models.enums import UserRole
from app.models.guide import GuideArticle
from app.models.user import User
from app.schemas.guide import GuideCreateRequest, GuideOut, GuideUpdateRequest

router = APIRouter(prefix="/guides", tags=["Buying Guides & FAQ (CRM-04)"])


@router.get("", response_model=list[GuideOut])
def list_published_guides(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[GuideOut]:
    cache_key = f"guides:published:{category or 'all'}"
    cached = cache.get_json(cache_key)
    if cached is not None:
        return [GuideOut.model_validate(item) for item in cached]

    stmt = select(GuideArticle).where(GuideArticle.is_published.is_(True))
    if category:
        stmt = stmt.where(GuideArticle.category == category)
    rows = list(db.scalars(stmt.order_by(GuideArticle.category, GuideArticle.title)).all())

    serialized = [GuideOut.model_validate(r).model_dump(mode="json") for r in rows]
    cache.set_json(cache_key, serialized, ttl_seconds=300)
    return [GuideOut.model_validate(r) for r in rows]


@router.post("", response_model=GuideOut, status_code=status.HTTP_201_CREATED)
def create_guide(
    payload: GuideCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.AGENT, UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> GuideArticle:
    exists = db.scalar(select(GuideArticle.id).where(GuideArticle.slug == payload.slug))
    if exists:
        raise HTTPException(status_code=409, detail="Guide slug already exists")

    article = GuideArticle(
        slug=payload.slug,
        category=payload.category,
        title=payload.title,
        content=payload.content,
        owner_id=current_user.id,
        is_published=payload.is_published,
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    cache.delete_prefix("guides:published:")
    return article


@router.patch("/{guide_id}", response_model=GuideOut)
def update_guide(
    guide_id: int,
    payload: GuideUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> GuideArticle:
    article = db.get(GuideArticle, guide_id)
    if not article:
        raise HTTPException(status_code=404, detail="Guide not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(article, field, value)

    article.version += 1
    article.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(article)
    cache.delete_prefix("guides:published:")
    return article
