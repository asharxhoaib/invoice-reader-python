"""Vendor template CRUD."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import AuthContext, get_auth_context
from src.db.session import get_session
from src.models.template import TemplateField, VendorTemplate
from src.repositories.template_repo import TemplateRepository
from src.schemas.template import TemplateCreate, TemplateResponse

router = APIRouter(prefix="/templates", tags=["templates"])


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: TemplateCreate,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> TemplateResponse:
    template = VendorTemplate(
        api_key_id=auth.api_key_id,
        vendor_name=payload.vendor_name,
        field_positions=payload.field_positions,
    )
    session.add(template)
    await session.flush()
    for field in payload.fields:
        session.add(
            TemplateField(
                template_id=template.id,
                field_name=field.field_name,
                anchor=field.anchor,
                hint=field.hint,
            )
        )
    await session.flush()
    await session.refresh(template, ["fields"])
    return TemplateResponse.model_validate(template)


@router.get("", response_model=list[TemplateResponse])
async def list_templates(
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[TemplateResponse]:
    templates = await TemplateRepository(session).list_for_key(auth.api_key_id)
    return [TemplateResponse.model_validate(t) for t in templates]
