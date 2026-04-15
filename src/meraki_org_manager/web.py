from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from meraki_org_manager.exceptions import MerakiOrgManagerError
from meraki_org_manager.gateway import MerakiDashboardGateway
from meraki_org_manager.logging_utils import configure_logging
from meraki_org_manager.models import DeploymentSpec
from meraki_org_manager.repository import ConfigRepository
from meraki_org_manager.services.deployment import DeploymentService
from meraki_org_manager.settings import AppSettings

PACKAGE_ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(PACKAGE_ROOT / "templates"))


def create_app(
    config_path: Path | None = None,
    settings: AppSettings | None = None,
) -> FastAPI:
    app_settings = settings or AppSettings.from_env()
    repository = ConfigRepository(config_path or app_settings.config_path)
    logger = configure_logging(app_settings.log_path, app_settings.log_level)

    app = FastAPI(title="Meraki Org Manager", version="0.1.0")
    app.mount("/static", StaticFiles(directory=str(PACKAGE_ROOT / "static")), name="static")
    app.state.settings = app_settings
    app.state.repository = repository
    app.state.logger = logger

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context=_build_context(request, repository=repository),
        )

    @app.get("/api/configurations/{org_name}")
    async def get_configuration(org_name: str) -> JSONResponse:
        deployment = repository.get_by_org_name(org_name)
        if deployment is None:
            return JSONResponse({"detail": "Configuration not found."}, status_code=404)
        return JSONResponse(deployment.model_dump(mode="json"))

    @app.post("/deployments", response_class=HTMLResponse)
    async def save_or_deploy(request: Request) -> HTMLResponse:
        form = await request.form()
        original_org_name = str(form.get("original_org_name", "")).strip() or None
        draft_payload = _deployment_payload_from_form(form)
        try:
            deployment = DeploymentSpec.model_validate(draft_payload)
        except ValidationError as exc:
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context=_build_context(
                    request,
                    repository=repository,
                    selected_org_name=original_org_name,
                    current_deployment=draft_payload,
                    error=str(exc),
                ),
            )

        repository.upsert(deployment, original_org_name=original_org_name)

        action = str(form.get("action", "save"))
        message = "Configuration saved to YAML."
        error = None
        result = None

        if action == "deploy":
            try:
                gateway = MerakiDashboardGateway(app_settings)
                service = DeploymentService(gateway, logger=logger)
                result = service.deploy(deployment)
                repository.upsert(result.deployment, original_org_name=original_org_name)
                message = "Deployment completed successfully."
            except MerakiOrgManagerError as exc:
                error = str(exc)
            except Exception as exc:  # pragma: no cover - defensive runtime handling
                error = str(exc)

        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context=_build_context(
                request,
                repository=repository,
                selected_org_name=deployment.organization.name,
                current_deployment=result.deployment if result else deployment,
                message=message,
                error=error,
                result=result.model_dump(mode="json") if result else None,
            ),
        )

    return app


def _build_context(
    request: Request,
    repository: ConfigRepository,
    selected_org_name: str | None = None,
    current_deployment: dict[str, Any] | DeploymentSpec | None = None,
    message: str | None = None,
    error: str | None = None,
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    active = repository.get_by_org_name(selected_org_name) if selected_org_name else None
    if current_deployment is not None:
        current = (
            current_deployment.model_dump(mode="json")
            if isinstance(current_deployment, DeploymentSpec)
            else current_deployment
        )
    elif active is not None:
        current = active.model_dump(mode="json")
    else:
        current = _blank_deployment()

    return {
        "request": request,
        "saved_orgs": repository.list_organization_names(),
        "selected_org_name": selected_org_name,
        "current_deployment": current,
        "current_deployment_json": json.dumps(current, indent=2),
        "message": message,
        "error": error,
        "result": result,
    }


def _blank_deployment() -> dict[str, Any]:
    return {
        "organization": {"id": "", "name": "", "management_details": []},
        "network": {
            "id": "",
            "name": "",
            "product_types": ["camera"],
            "time_zone": "Europe/Bratislava",
            "tags": ["camera"],
            "notes": "",
        },
        "devices": [
            {"sku": "", "serial": "Q234-ABCD-0001", "name": "", "tags": [], "notes": ""},
            {"sku": "", "serial": "Q234-ABCD-0002", "name": "", "tags": [], "notes": ""},
        ],
        "options": {
            "allow_reassign_devices": False,
            "wait_for_device_seconds": 90,
            "poll_interval_seconds": 3,
        },
        "last_deployed_at": "",
    }


def _deployment_payload_from_form(form: Any) -> dict[str, Any]:
    device_skus = form.getlist("device_sku")
    device_serials = form.getlist("device_serial")
    device_names = form.getlist("device_name")
    device_tags = form.getlist("device_tags")
    device_notes = form.getlist("device_notes")

    devices = []
    for sku, serial, name, tags, notes in zip(
        device_skus,
        device_serials,
        device_names,
        device_tags,
        device_notes,
        strict=False,
    ):
        if not any([sku, serial, name, tags, notes]):
            continue
        devices.append(
            {
                "sku": str(sku).strip(),
                "serial": str(serial).strip(),
                "name": str(name).strip(),
                "tags": str(tags).strip(),
                "notes": str(notes).strip(),
            }
        )

    payload = {
        "organization": {
            "name": str(form.get("org_name", "")).strip(),
        },
        "network": {
            "name": str(form.get("network_name", "")).strip(),
            "product_types": ["camera"],
            "time_zone": str(form.get("network_time_zone", "Europe/Bratislava")).strip(),
            "tags": str(form.get("network_tags", "")).strip(),
            "notes": str(form.get("network_notes", "")).strip(),
        },
        "devices": devices,
        "options": {
            "allow_reassign_devices": bool(form.get("allow_reassign_devices")),
            "wait_for_device_seconds": int(form.get("wait_for_device_seconds", 90)),
            "poll_interval_seconds": float(form.get("poll_interval_seconds", 3)),
        },
    }

    existing_org_id = str(form.get("org_id", "")).strip()
    if existing_org_id:
        payload["organization"]["id"] = existing_org_id

    existing_network_id = str(form.get("network_id", "")).strip()
    if existing_network_id:
        payload["network"]["id"] = existing_network_id

    last_deployed_at = str(form.get("last_deployed_at", "")).strip()
    if last_deployed_at:
        payload["last_deployed_at"] = last_deployed_at

    return payload
