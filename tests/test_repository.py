from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from meraki_org_manager.models import DeploymentSpec
from meraki_org_manager.repository import ConfigRepository


class ConfigRepositoryTests(unittest.TestCase):
    def test_upsert_and_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repository = ConfigRepository(Path(tmpdir) / "organizations.yaml")
            deployment = DeploymentSpec.model_validate(
                {
                    "organization": {"name": "Org A"},
                    "network": {"name": "Network A", "product_types": ["camera"]},
                    "devices": [
                        {"sku": "MV22", "serial": "Q234ABCD0001", "name": "Camera A"},
                    ],
                }
            )

            repository.upsert(deployment)
            loaded = repository.get_by_org_name("Org A")

            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.network.name, "Network A")
            self.assertEqual(loaded.devices[0].serial, "Q234-ABCD-0001")

    def test_loads_example_when_primary_config_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            example_path = Path(tmpdir) / "organizations.yaml.example"
            example_path.write_text(
                "deployments:\n"
                "  - organization:\n"
                "      name: Example Org\n"
                "    network:\n"
                "      name: Example Network\n"
                "      product_types:\n"
                "        - camera\n"
                "    devices:\n"
                "      - sku: MV22\n"
                "        serial: Q234ABCD0001\n"
                "        name: Example Camera\n",
                encoding="utf-8",
            )
            repository = ConfigRepository(Path(tmpdir) / "organizations.yaml")

            loaded = repository.get_by_org_name("Example Org")

            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.network.name, "Example Network")


if __name__ == "__main__":
    unittest.main()
