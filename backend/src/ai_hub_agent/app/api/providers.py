from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from ai_hub_agent.app.dependencies import get_provider_manager
from ai_hub_agent.app.models.base import AppModel
from ai_hub_agent.app.providers.manager import ProviderManager
from ai_hub_agent.app.providers.models import (
    ProviderCapability,
    ProviderHealth,
    ProviderMetadata,
    ProviderSession,
)


class SessionCreateRequest(AppModel):
    provider_id: str
    context: dict[str, object] = Field(default_factory=dict)
    variables: dict[str, object] = Field(default_factory=dict)
    metadata: dict[str, object] = Field(default_factory=dict)


router = APIRouter(prefix="/providers", tags=["Providers"])


@router.get("", response_model=list[ProviderMetadata])
def list_providers(
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> list[ProviderMetadata]:
    return provider_manager.list_providers()


@router.get("/{provider_id}", response_model=ProviderMetadata)
def get_provider(
    provider_id: str,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderMetadata:
    registration = provider_manager.registry.get(provider_id)
    if registration is None:
        raise HTTPException(status_code=404, detail="provider not found")
    return registration.metadata


@router.get("/{provider_id}/health", response_model=ProviderHealth)
def provider_health(
    provider_id: str,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderHealth:
    try:
        return provider_manager.health_check(provider_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="provider not found") from exc


@router.get("/{provider_id}/capabilities", response_model=list[ProviderCapability])
def provider_capabilities(
    provider_id: str,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> list[ProviderCapability]:
    provider = provider_manager.get_provider(provider_id)
    if provider is not None:
        return provider.capabilities()
    registration = provider_manager.registry.get(provider_id)
    if registration is None:
        raise HTTPException(status_code=404, detail="provider not found")
    return registration.metadata.capabilities


@router.get("/{provider_id}/sessions", response_model=list[ProviderSession])
def list_sessions(
    provider_id: str,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> list[ProviderSession]:
    return provider_manager.list_sessions(provider_id)


@router.get("/sessions/{session_id}", response_model=ProviderSession)
def get_session(
    session_id: UUID,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderSession:
    try:
        return provider_manager.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc


@router.post("/{provider_id}/connect", response_model=ProviderMetadata)
def connect_provider(
    provider_id: str,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderMetadata:
    try:
        provider_manager.connect_provider(provider_id)
        registration = provider_manager.registry.get(provider_id)
        if registration is None:
            raise HTTPException(status_code=404, detail="provider not found")
        return registration.metadata
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="provider not found") from exc


@router.post("/{provider_id}/disconnect", response_model=ProviderMetadata)
def disconnect_provider(
    provider_id: str,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderMetadata:
    try:
        provider_manager.disconnect_provider(provider_id)
        registration = provider_manager.registry.get(provider_id)
        if registration is None:
            raise HTTPException(status_code=404, detail="provider not found")
        return registration.metadata
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="provider not found") from exc


@router.post("/{provider_id}/sessions", response_model=ProviderSession)
def create_session(
    provider_id: str,
    request: SessionCreateRequest,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderSession:
    if request.provider_id != provider_id:
        raise HTTPException(status_code=400, detail="provider_id mismatch")
    try:
        return provider_manager.create_session(
            provider_id,
            context=request.context,
            variables=request.variables,
            metadata=request.metadata,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="provider not found") from exc


@router.post("/sessions/{session_id}/suspend", response_model=ProviderSession)
def suspend_session(
    session_id: UUID,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderSession:
    try:
        return provider_manager.suspend_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc


@router.post("/sessions/{session_id}/resume", response_model=ProviderSession)
def resume_session(
    session_id: UUID,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderSession:
    try:
        return provider_manager.resume_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc


@router.post("/sessions/{session_id}/close", response_model=ProviderSession)
def close_session(
    session_id: UUID,
    provider_manager: ProviderManager = Depends(get_provider_manager),
) -> ProviderSession:
    try:
        return provider_manager.close_session(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc
