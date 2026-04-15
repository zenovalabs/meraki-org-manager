from __future__ import annotations

from pathlib import Path

import yaml

from meraki_org_manager.models import DeploymentCatalog, DeploymentSpec


class ConfigRepository:
    def __init__(self, path: Path):
        self.path = path

    def load_catalog(self) -> DeploymentCatalog:
        source_path = self._resolve_source_path()
        if source_path is None:
            return DeploymentCatalog()
        payload = yaml.safe_load(source_path.read_text(encoding="utf-8")) or {}
        return DeploymentCatalog.model_validate(payload)

    def save_catalog(self, catalog: DeploymentCatalog) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = catalog.model_dump(mode="python", exclude_none=True)
        self.path.write_text(
            yaml.safe_dump(payload, sort_keys=False, default_flow_style=False, allow_unicode=False),
            encoding="utf-8",
        )

    def _resolve_source_path(self) -> Path | None:
        if self.path.exists():
            return self.path
        example_path = self.path.with_suffix(f"{self.path.suffix}.example")
        if example_path.exists():
            return example_path
        return None

    def list_organization_names(self) -> list[str]:
        catalog = self.load_catalog()
        return [deployment.organization.name for deployment in catalog.deployments]

    def get_by_org_name(self, org_name: str) -> DeploymentSpec | None:
        target = org_name.casefold()
        catalog = self.load_catalog()
        for deployment in catalog.deployments:
            if deployment.organization.name.casefold() == target:
                return deployment
        return None

    def upsert(self, deployment: DeploymentSpec, original_org_name: str | None = None) -> DeploymentCatalog:
        catalog = self.load_catalog()
        target_name = (original_org_name or deployment.organization.name).casefold()
        replacement_index: int | None = None

        for index, existing in enumerate(catalog.deployments):
            existing_id = existing.organization.id
            incoming_id = deployment.organization.id
            if incoming_id and existing_id and incoming_id == existing_id:
                replacement_index = index
                break
            if existing.organization.name.casefold() == target_name:
                replacement_index = index
                break

        if replacement_index is None:
            catalog.deployments.append(deployment)
        else:
            catalog.deployments[replacement_index] = deployment

        self.save_catalog(catalog)
        return catalog
