from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ProductType = Literal[
    "appliance",
    "camera",
    "campusGateway",
    "cellularGateway",
    "secureConnect",
    "sensor",
    "switch",
    "systemsManager",
    "wireless",
    "wirelessController",
]

SERIAL_COMPACT_PATTERN = re.compile(r"^[A-Z0-9]{12}$")


def _normalize_string_list(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = [piece.strip() for piece in value.split(",")]
    else:
        items = [str(piece).strip() for piece in value]
    normalized: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not item:
            continue
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(item)
    return normalized


def _normalize_serial(value: str) -> str:
    compact = re.sub(r"[^A-Za-z0-9]", "", value).upper()
    if not SERIAL_COMPACT_PATTERN.fullmatch(compact):
        raise ValueError("Serial must contain 12 alphanumeric characters.")
    return f"{compact[:4]}-{compact[4:8]}-{compact[8:]}"


class ManagementDetail(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str
    value: str = ""

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value:
            raise ValueError("Management detail name is required.")
        return value


class OrganizationSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str | None = None
    name: str
    management_details: list[ManagementDetail] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value:
            raise ValueError("Organization name is required.")
        return value


class NetworkSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str | None = None
    name: str
    product_types: list[ProductType] = Field(default_factory=lambda: ["camera"])
    time_zone: str = "Europe/Bratislava"
    tags: list[str] = Field(default_factory=list)
    notes: str = ""

    @field_validator("name", "time_zone")
    @classmethod
    def validate_required(cls, value: str) -> str:
        if not value:
            raise ValueError("Field cannot be empty.")
        return value

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value: str | list[str] | None) -> list[str]:
        return _normalize_string_list(value)

    @field_validator("product_types")
    @classmethod
    def deduplicate_product_types(cls, value: list[ProductType]) -> list[ProductType]:
        if not value:
            raise ValueError("At least one product type is required.")
        deduped: list[ProductType] = []
        seen: set[str] = set()
        for item in value:
            if item in seen:
                continue
            seen.add(item)
            deduped.append(item)
        return deduped


class DeviceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sku: str
    serial: str
    name: str
    tags: list[str] = Field(default_factory=list)
    notes: str = ""

    @field_validator("sku", "name")
    @classmethod
    def validate_required(cls, value: str) -> str:
        if not value:
            raise ValueError("Field cannot be empty.")
        return value

    @field_validator("tags", mode="before")
    @classmethod
    def normalize_tags(cls, value: str | list[str] | None) -> list[str]:
        return _normalize_string_list(value)

    @field_validator("serial", mode="before")
    @classmethod
    def normalize_serial(cls, value: str) -> str:
        return _normalize_serial(value)


class DeploymentOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allow_reassign_devices: bool = False
    wait_for_device_seconds: int = 90
    poll_interval_seconds: float = 3.0

    @field_validator("wait_for_device_seconds")
    @classmethod
    def validate_wait(cls, value: int) -> int:
        if value < 0:
            raise ValueError("wait_for_device_seconds must be >= 0.")
        return value

    @field_validator("poll_interval_seconds")
    @classmethod
    def validate_poll(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("poll_interval_seconds must be > 0.")
        return value


class DeploymentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization: OrganizationSpec
    network: NetworkSpec
    devices: list[DeviceSpec]
    options: DeploymentOptions = Field(default_factory=DeploymentOptions)
    last_deployed_at: str | None = None

    @model_validator(mode="after")
    def validate_devices(self) -> DeploymentSpec:
        if not self.devices:
            raise ValueError("At least one device must be defined.")
        seen: set[str] = set()
        for device in self.devices:
            if device.serial in seen:
                raise ValueError(f"Duplicate device serial {device.serial}.")
            seen.add(device.serial)
        return self

    def touch_deployed(self) -> None:
        self.last_deployed_at = datetime.now(timezone.utc).isoformat()


class DeploymentCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deployments: list[DeploymentSpec] = Field(default_factory=list)


class DeploymentOperation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resource: str
    action: str
    message: str


class DeploymentResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deployment: DeploymentSpec
    operations: list[DeploymentOperation] = Field(default_factory=list)
