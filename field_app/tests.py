import json
from pathlib import Path
from django.conf import settings
from django.test import TestCase


class FieldAppPwaTests(TestCase):
    def test_pwa_routes_and_headers(self):
        self.assertEqual(self.client.get("/app/").status_code, 200)
        self.assertEqual(self.client.get("/app/login/").status_code, 200)

        manifest = self.client.get("/manifest.json")
        self.assertEqual(manifest.status_code, 200)
        data = json.loads(manifest.content)
        self.assertEqual(data["short_name"], "KulaCare")
        self.assertEqual(data["theme_color"], "#0F766E")

        sw = self.client.get("/sw.js")
        self.assertEqual(sw.status_code, 200)
        self.assertEqual(sw["Service-Worker-Allowed"], "/")

    def test_rules_and_i18n_json_valid(self):
        rules_path = Path(settings.BASE_DIR) / "static" / "rules" / "rules_v1.json"
        i18n_path = Path(settings.BASE_DIR) / "static" / "i18n" / "en.json"

        rules = json.loads(rules_path.read_text(encoding="utf-8"))
        en = json.loads(i18n_path.read_text(encoding="utf-8"))

        self.assertEqual(rules["version"], "imci-child-2014-v1.0")
        self.assertGreaterEqual(len(rules["rules"]), 18)

        # Every rule's label_key and suggestion_key must exist in en.json
        for rule in rules["rules"]:
            self.assertIn(rule["label_key"], en, f"Missing i18n key: {rule['label_key']}")
            self.assertIn(rule["suggestion_key"], en, f"Missing i18n key: {rule['suggestion_key']}")
            self.assertIn("student-adapted", rule["status"])
