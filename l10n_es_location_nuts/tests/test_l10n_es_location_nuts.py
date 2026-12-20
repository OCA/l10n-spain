# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from unittest.mock import MagicMock, patch

from odoo.tests.common import TransactionCase

MOCK_PATH = "odoo.addons.base_location_nuts.wizard.nuts_import.requests.get"


def _binding(code, name, level, parent=None):
    binding = {
        "code": {"value": code},
        "region_name": {"value": f"{code} {name}"},
        "level": {"value": str(level)},
    }
    if parent:
        binding["parent"] = {"value": parent}
    return binding


def _mock_response():
    response = MagicMock()
    response.json.return_value = {
        "results": {
            "bindings": [
                _binding("ES", "España", 0),
                _binding("ES3", "Comunidad de Madrid", 1, "ES"),
                _binding("ES30", "Comunidad de Madrid", 2, "ES3"),
                _binding("ES300", "Madrid", 3, "ES30"),
                _binding("ES5", "Este", 1, "ES"),
                _binding("ES51", "Cataluña", 2, "ES5"),
                _binding("ES511", "Barcelona", 3, "ES51"),
                _binding("ESZ", "Extra-Regio NUTS 1", 1, "ES"),
                _binding("ESZZ", "Extra-Regio NUTS 2", 2, "ESZ"),
                _binding("ESZZZ", "Extra-Regio NUTS 3", 3, "ESZZ"),
            ]
        }
    }
    return response


class TestL10nEsLocationNuts(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.nuts_model = cls.env["res.partner.nuts"]
        wizard = cls.env["nuts.import"].create({})
        with patch(MOCK_PATH, return_value=_mock_response()):
            wizard.import_update_partner_nuts()

    def _nut(self, code):
        return self.nuts_model.search([("code", "=", code)])

    def test_spain_state_level(self):
        self.assertEqual(self.env.ref("base.es").state_level, 4)

    def test_nuts_mapped_to_spanish_states(self):
        self.assertEqual(self._nut("ES300").state_id, self.env.ref("base.state_es_m"))
        self.assertEqual(self._nut("ES511").state_id, self.env.ref("base.state_es_b"))

    def test_extra_regio_without_state(self):
        nut = self._nut("ESZZZ")
        self.assertTrue(nut)
        self.assertFalse(nut.state_id)
