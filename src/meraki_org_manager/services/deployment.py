from __future__ import annotations

import logging
import time
from typing import Any

from meraki_org_manager.exceptions import ConfigurationError, DeploymentConflictError
from meraki_org_manager.models import (
    DeploymentOperation,
    DeploymentResult,
    DeploymentSpec,
    DeviceSpec,
    NetworkSpec,
    OrganizationSpec,
)

UNASSIGNED = object()


class DeploymentService:
    def __init__(self, gateway: Any, logger: logging.Logger | None = None):
        self.gateway = gateway
        self.logger = logger or logging.getLogger("meraki_org_manager")

    def deploy(self, deployment: DeploymentSpec) -> DeploymentResult:
        operations: list[DeploymentOperation] = []
        self.logger.info(
            "Starting deployment for organization '%s' and network '%s'.",
            deployment.organization.name,
            deployment.network.name,
        )

        organization = self._ensure_organization(deployment.organization, operations)
        deployment.organization.id = organization["id"]

        network = self._ensure_network(deployment.organization.id, deployment.network, operations)
        deployment.network.id = network["id"]

        for device in deployment.devices:
            self._ensure_device(deployment, device, operations)

        deployment.touch_deployed()
        self.logger.info(
            "Deployment finished for organization '%s'.",
            deployment.organization.name,
        )
        return DeploymentResult(deployment=deployment, operations=operations)

    def _ensure_organization(
        self,
        organization_spec: OrganizationSpec,
        operations: list[DeploymentOperation],
    ) -> dict[str, Any]:
        organizations = self.gateway.list_organizations()

        existing = None
        if organization_spec.id:
            existing = next(
                (item for item in organizations if item.get("id") == organization_spec.id),
                None,
            )
        if existing is None:
            existing = next(
                (item for item in organizations if item.get("name", "").casefold() == organization_spec.name.casefold()),
                None,
            )

        if existing is None:
            created = self.gateway.create_organization(
                organization_spec.name,
                management_details=organization_spec.management_details,
            )
            operations.append(
                DeploymentOperation(
                    resource="organization",
                    action="created",
                    message=f"Created organization '{organization_spec.name}'.",
                )
            )
            return created

        needs_update = existing.get("name") != organization_spec.name
        if needs_update or organization_spec.management_details:
            updated = self.gateway.update_organization(
                existing["id"],
                organization_spec.name,
                management_details=organization_spec.management_details,
            )
            operations.append(
                DeploymentOperation(
                    resource="organization",
                    action="updated",
                    message=f"Updated organization '{organization_spec.name}'.",
                )
            )
            return updated

        operations.append(
            DeploymentOperation(
                resource="organization",
                action="reused",
                message=f"Reused organization '{organization_spec.name}'.",
            )
        )
        return existing

    def _ensure_network(
        self,
        organization_id: str,
        network_spec: NetworkSpec,
        operations: list[DeploymentOperation],
    ) -> dict[str, Any]:
        networks = self.gateway.list_networks(organization_id)

        existing = None
        if network_spec.id:
            existing = next((item for item in networks if item.get("id") == network_spec.id), None)
        if existing is None:
            existing = next(
                (item for item in networks if item.get("name", "").casefold() == network_spec.name.casefold()),
                None,
            )

        if existing is None:
            created = self.gateway.create_network(
                organization_id=organization_id,
                name=network_spec.name,
                product_types=network_spec.product_types,
                time_zone=network_spec.time_zone,
                tags=network_spec.tags,
                notes=network_spec.notes,
            )
            operations.append(
                DeploymentOperation(
                    resource="network",
                    action="created",
                    message=f"Created network '{network_spec.name}'.",
                )
            )
            return created

        existing_product_types = set(existing.get("productTypes", []))
        desired_product_types = list(existing_product_types.union(network_spec.product_types))
        needs_update = any(
            [
                existing.get("name") != network_spec.name,
                existing.get("timeZone") != network_spec.time_zone,
                sorted(existing.get("tags", [])) != sorted(network_spec.tags),
                (existing.get("notes") or "") != network_spec.notes,
                set(network_spec.product_types) != existing_product_types,
            ]
        )

        if needs_update:
            updated = self.gateway.update_network(
                network_id=existing["id"],
                name=network_spec.name,
                product_types=desired_product_types,
                time_zone=network_spec.time_zone,
                tags=network_spec.tags,
                notes=network_spec.notes,
            )
            operations.append(
                DeploymentOperation(
                    resource="network",
                    action="updated",
                    message=f"Updated network '{network_spec.name}'.",
                )
            )
            return updated

        operations.append(
            DeploymentOperation(
                resource="network",
                action="reused",
                message=f"Reused network '{network_spec.name}'.",
            )
        )
        return existing

    def _ensure_device(
        self,
        deployment: DeploymentSpec,
        device_spec: DeviceSpec,
        operations: list[DeploymentOperation],
    ) -> None:
        organization_id = deployment.organization.id
        network_id = deployment.network.id
        if not organization_id or not network_id:
            raise ConfigurationError("Organization and network IDs must exist before device deploy.")

        inventory_device = self.gateway.get_inventory_device(organization_id, device_spec.serial)
        if inventory_device is None:
            self.gateway.claim_into_organization_inventory(organization_id, [device_spec.serial])
            operations.append(
                DeploymentOperation(
                    resource="device",
                    action="claimed_to_inventory",
                    message=f"Claimed {device_spec.serial} into organization inventory.",
                )
            )
            inventory_device = self._wait_for_inventory_device(
                organization_id=organization_id,
                serial=device_spec.serial,
                expected_network=None,
                options=deployment.options,
            )
        else:
            operations.append(
                DeploymentOperation(
                    resource="device",
                    action="verified",
                    message=f"Verified inventory presence for {device_spec.serial}.",
                )
            )

        current_network_id = inventory_device.get("networkId")
        if current_network_id == network_id:
            operations.append(
                DeploymentOperation(
                    resource="device",
                    action="reused",
                    message=f"Device {device_spec.serial} is already in target network.",
                )
            )
        elif current_network_id:
            if not deployment.options.allow_reassign_devices:
                raise DeploymentConflictError(
                    f"Device {device_spec.serial} already belongs to network {current_network_id}."
                )
            self.gateway.remove_network_device(current_network_id, device_spec.serial)
            operations.append(
                DeploymentOperation(
                    resource="device",
                    action="removed_from_network",
                    message=f"Removed {device_spec.serial} from network {current_network_id}.",
                )
            )
            self._wait_for_inventory_device(
                organization_id=organization_id,
                serial=device_spec.serial,
                expected_network=UNASSIGNED,
                options=deployment.options,
            )
            self.gateway.claim_network_devices(network_id, [device_spec.serial], add_atomically=True)
            operations.append(
                DeploymentOperation(
                    resource="device",
                    action="claimed_to_network",
                    message=f"Claimed {device_spec.serial} into network {network_id}.",
                )
            )
        else:
            self.gateway.claim_network_devices(network_id, [device_spec.serial], add_atomically=True)
            operations.append(
                DeploymentOperation(
                    resource="device",
                    action="claimed_to_network",
                    message=f"Claimed {device_spec.serial} into network {network_id}.",
                )
            )

        self._wait_for_inventory_device(
            organization_id=organization_id,
            serial=device_spec.serial,
            expected_network=network_id,
            options=deployment.options,
        )
        self._update_device_with_retry(device_spec, deployment.options)
        operations.append(
            DeploymentOperation(
                resource="device",
                action="updated",
                message=f"Updated device {device_spec.serial} name to '{device_spec.name}'.",
            )
        )

    def _wait_for_inventory_device(
        self,
        organization_id: str,
        serial: str,
        expected_network: str | object | None,
        options: Any,
    ) -> dict[str, Any]:
        deadline = time.monotonic() + options.wait_for_device_seconds
        last_seen: dict[str, Any] | None = None

        while True:
            current = self.gateway.get_inventory_device(organization_id, serial)
            if current is not None:
                last_seen = current
                network_id = current.get("networkId")
                if expected_network is UNASSIGNED and not network_id:
                    return current
                if expected_network is None:
                    return current
                if expected_network == network_id:
                    return current

            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Timed out while waiting for device {serial}. Last seen state: {last_seen!r}"
                )
            time.sleep(options.poll_interval_seconds)

    def _update_device_with_retry(self, device_spec: DeviceSpec, options: Any) -> None:
        deadline = time.monotonic() + options.wait_for_device_seconds
        while True:
            try:
                self.gateway.update_device(
                    serial=device_spec.serial,
                    name=device_spec.name,
                    tags=device_spec.tags,
                    notes=device_spec.notes,
                )
                return
            except Exception:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(options.poll_interval_seconds)
