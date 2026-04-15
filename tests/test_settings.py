from __future__ import annotations

import unittest

from meraki_org_manager.settings import DEFAULT_CALLER, normalize_meraki_caller


class SettingsTests(unittest.TestCase):
    def test_invalid_caller_falls_back_to_default(self) -> None:
        self.assertEqual(normalize_meraki_caller("Meraki Org Manager"), DEFAULT_CALLER)

    def test_valid_caller_is_preserved(self) -> None:
        self.assertEqual(
            normalize_meraki_caller("MerakiOrgManager/0.1.0 MerakiNewOrgDev"),
            "MerakiOrgManager/0.1.0 MerakiNewOrgDev",
        )

    def test_special_characters_are_removed(self) -> None:
        self.assertEqual(
            normalize_meraki_caller("Meraki-Org-Manager/0.1.0 Filippo-Hronsky"),
            "MerakiOrgManager/0.1.0 FilippoHronsky",
        )


if __name__ == "__main__":
    unittest.main()
