from __future__ import annotations

from typing import Any

from meraki_org_manager.exceptions import MissingCredentialError
from meraki_org_manager.models import ManagementDetail
from meraki_org_manager.settings import AppSettings


class MerakiDashboardGateway:
    def __init__(self, settings: AppSettings):
        if not settings.api_key:
            raise MissingCredentialError("MERAKI_DASHBOARD_API_KEY is missing in .env.")

        try:
            import meraki
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "The 'meraki' package is not installed. Run 'pip install -e .' first."
            ) from exc

        kwargs: dict[str, Any] = {
            "api_key": settings.api_key,
            "wait_on_rate_limit": True,
            "maximum_retries": 3,
            "caller": settings.caller,
            "suppress_logging": True,
        }
        if settings.api_base_url:
            kwargs["base_url"] = settings.api_base_url
        self._dashboard = meraki.DashboardAPI(**kwargs)

    def list_organizations(self) -> list[dict[str, Any]]:
        return self._dashboard.organizations.getOrganizations()

    def create_organization(
        self,
        name: str,
        management_details: list[ManagementDetail] | None = None,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"name": name}
        if management_details:
            kwargs["management"] = {
                "details": [detail.model_dump(mode="python") for detail in management_details]
            }
        return self._dashboard.organizations.createOrganization(**kwargs)

    def update_organization(
        self,
        organization_id: str,
        name: str,
        management_details: list[ManagementDetail] | None = None,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"name": name}
        if management_details:
            kwargs["management"] = {
                "details": [detail.model_dump(mode="python") for detail in management_details]
            }
        return self._dashboard.organizations.updateOrganization(organization_id, **kwargs)

    def list_networks(self, organization_id: str) -> list[dict[str, Any]]:
        return self._dashboard.organizations.getOrganizationNetworks(
            organization_id,
            total_pages="all",
        )

    def create_network(
        self,
        organization_id: str,
        name: str,
        product_types: list[str],
        time_zone: str,
        tags: list[str],
        notes: str,
    ) -> dict[str, Any]:
        return self._dashboard.organizations.createOrganizationNetwork(
            organization_id,
            name=name,
            productTypes=product_types,
            timeZone=time_zone,
            tags=tags,
            notes=notes,
        )

    def update_network(
        self,
        network_id: str,
        name: str,
        product_types: list[str],
        time_zone: str,
        tags: list[str],
        notes: str,
    ) -> dict[str, Any]:
        return self._dashboard.networks.updateNetwork(
            network_id,
            name=name,
            productTypes=product_types,
            timeZone=time_zone,
            tags=tags,
            notes=notes,
        )

    def get_inventory_device(self, organization_id: str, serial: str) -> dict[str, Any] | None:
        try:
            return self._dashboard.organizations.getOrganizationInventoryDevice(organization_id, serial)
        except Exception as exc:  # pragma: no cover - depends on SDK exception type
            if getattr(exc, "status", None) == 404:
                return None
            raise

    def claim_into_organization_inventory(self, organization_id: str, serials: list[str]) -> Any:
        return self._dashboard.organizations.claimIntoOrganizationInventory(
            organization_id,
            serials=serials,
        )

    def claim_network_devices(self, network_id: str, serials: list[str], add_atomically: bool = True) -> Any:
        return self._dashboard.networks.claimNetworkDevices(
            network_id,
            serials=serials,
            addAtomically=add_atomically,
        )

    def remove_network_device(self, network_id: str, serial: str) -> Any:
        return self._dashboard.networks.removeNetworkDevices(network_id, serial)

    def update_device(self, serial: str, name: str, tags: list[str], notes: str) -> dict[str, Any]:
        return self._dashboard.devices.updateDevice(
            serial,
            name=name,
            tags=tags,
            notes=notes,
        )
