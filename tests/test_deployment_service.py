from __future__ import annotations

import logging
import unittest

from meraki_org_manager.exceptions import DeploymentConflictError
from meraki_org_manager.models import DeploymentSpec
from meraki_org_manager.services.deployment import DeploymentService


class FakeGateway:
    def __init__(self) -> None:
        self.organizations: dict[str, dict] = {}
        self.networks: dict[str, dict] = {}
        self.inventory: dict[str, dict] = {}
        self.devices: dict[str, dict] = {}
        self.organization_seq = 0
        self.network_seq = 0

    def list_organizations(self) -> list[dict]:
        return list(self.organizations.values())

    def create_organization(self, name: str, management_details=None) -> dict:
        self.organization_seq += 1
        org = {"id": f"org_{self.organization_seq}", "name": name}
        self.organizations[org["id"]] = org
        return org

    def update_organization(self, organization_id: str, name: str, management_details=None) -> dict:
        self.organizations[organization_id]["name"] = name
        return self.organizations[organization_id]

    def list_networks(self, organization_id: str) -> list[dict]:
        return [network for network in self.networks.values() if network["organizationId"] == organization_id]

    def create_network(self, organization_id: str, name: str, product_types, time_zone, tags, notes) -> dict:
        self.network_seq += 1
        network = {
            "id": f"net_{self.network_seq}",
            "organizationId": organization_id,
            "name": name,
            "productTypes": list(product_types),
            "timeZone": time_zone,
            "tags": list(tags),
            "notes": notes,
        }
        self.networks[network["id"]] = network
        return network

    def update_network(self, network_id: str, name: str, product_types, time_zone, tags, notes) -> dict:
        network = self.networks[network_id]
        network.update(
            {
                "name": name,
                "productTypes": list(product_types),
                "timeZone": time_zone,
                "tags": list(tags),
                "notes": notes,
            }
        )
        return network

    def get_inventory_device(self, organization_id: str, serial: str) -> dict | None:
        device = self.inventory.get(serial)
        if device and device["organizationId"] == organization_id:
            return device
        return None

    def claim_into_organization_inventory(self, organization_id: str, serials: list[str]) -> None:
        for serial in serials:
            self.inventory[serial] = {
                "organizationId": organization_id,
                "serial": serial,
                "networkId": None,
            }

    def claim_network_devices(self, network_id: str, serials: list[str], add_atomically: bool = True) -> None:
        for serial in serials:
            self.inventory[serial]["networkId"] = network_id

    def remove_network_device(self, network_id: str, serial: str) -> None:
        self.inventory[serial]["networkId"] = None

    def update_device(self, serial: str, name: str, tags: list[str], notes: str) -> dict:
        device = self.devices.setdefault(serial, {"serial": serial})
        device.update({"name": name, "tags": list(tags), "notes": notes})
        return device


class DeploymentServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = DeploymentService(FakeGateway(), logger=logging.getLogger("test"))

    def test_creates_org_network_and_devices(self) -> None:
        deployment = DeploymentSpec.model_validate(
            {
                "organization": {"name": "Org A"},
                "network": {"name": "Network A", "product_types": ["camera"]},
                "devices": [
                    {"sku": "MV22", "serial": "Q234ABCD0001", "name": "Lobby"},
                    {"sku": "MV72", "serial": "Q234ABCD0002", "name": "Warehouse"},
                ],
                "options": {"wait_for_device_seconds": 0, "poll_interval_seconds": 0.1},
            }
        )

        result = self.service.deploy(deployment)

        self.assertEqual(result.deployment.organization.id, "org_1")
        self.assertEqual(result.deployment.network.id, "net_1")
        self.assertEqual(len(result.operations), 8)

    def test_detects_device_conflict_without_reassign(self) -> None:
        gateway = FakeGateway()
        gateway.organizations["org_1"] = {"id": "org_1", "name": "Org A"}
        gateway.networks["net_1"] = {
            "id": "net_1",
            "organizationId": "org_1",
            "name": "Network A",
            "productTypes": ["camera"],
            "timeZone": "Europe/Bratislava",
            "tags": [],
            "notes": "",
        }
        gateway.inventory["Q234-ABCD-0001"] = {
            "organizationId": "org_1",
            "serial": "Q234-ABCD-0001",
            "networkId": "net_other",
        }
        service = DeploymentService(gateway, logger=logging.getLogger("test"))
        deployment = DeploymentSpec.model_validate(
            {
                "organization": {"name": "Org A", "id": "org_1"},
                "network": {"name": "Network A", "id": "net_1", "product_types": ["camera"]},
                "devices": [
                    {"sku": "MV22", "serial": "Q234ABCD0001", "name": "Lobby"},
                ],
                "options": {"wait_for_device_seconds": 0, "poll_interval_seconds": 0.1},
            }
        )

        with self.assertRaises(DeploymentConflictError):
            service.deploy(deployment)


if __name__ == "__main__":
    unittest.main()
