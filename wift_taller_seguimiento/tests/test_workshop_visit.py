from odoo.exceptions import AccessError
from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestWorkshopVisit(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.customer = env["res.partner"].create({"name": "Cliente Uno SpA", "is_company": True})
        cls.other_customer = env["res.partner"].create({"name": "Cliente Dos SpA", "is_company": True})
        cls.portal_user = new_test_user(env, login="cliente1", groups="base.group_portal",
                                        password="cliente1cliente1")
        cls.portal_user.partner_id.parent_id = cls.customer
        cls.other_portal_user = new_test_user(env, login="cliente2", groups="base.group_portal",
                                              password="cliente2cliente2")
        cls.other_portal_user.partner_id.parent_id = cls.other_customer
        cls.workshop = env["res.partner"].create({
            "name": "Taller Los Andes", "is_workshop": True, "is_company": True,
            "street": "Av. Vicuña Mackenna 1234", "city": "Santiago",
            "country_id": env.ref("base.cl").id, "phone": "+56 2 2345 6789",
        })
        brand = env["fleet.vehicle.model.brand"].create({"name": "Toyota"})
        model = env["fleet.vehicle.model"].create({"name": "Hilux", "brand_id": brand.id})
        cls.vehicle = env["fleet.vehicle"].create({
            "model_id": model.id, "license_plate": "ABCD12", "driver_id": cls.customer.id,
        })
        cls.visit = env["fleet.workshop.visit"].create({
            "vehicle_id": cls.vehicle.id,
            "workshop_id": cls.workshop.id,
            "reason": "Ruido en frenos",
        })

    def test_defaults_and_state_updates(self):
        visit = self.visit
        self.assertTrue(visit.name.startswith("TAL/"))
        self.assertEqual(visit.partner_id, self.customer)
        self.assertIn("Vicuña Mackenna", visit.workshop_address)
        self.assertEqual(len(visit.update_ids), 1)
        visit.action_diagnosis()
        visit.action_in_repair()
        self.assertEqual(visit.progress, 60)
        self.assertEqual(len(visit.update_ids), 3)
        self.env["fleet.workshop.visit.update"].create({
            "visit_id": visit.id, "title": "Pastillas cambiadas",
            "description": "Se reemplazaron las pastillas delanteras."})
        self.assertEqual(len(visit.update_ids), 4)
        visit.action_quality_check()
        visit.action_ready()
        visit.action_delivered()
        self.assertTrue(visit.date_out)
        self.assertEqual(self.vehicle.workshop_visit_count, 1)

    def test_portal_access_rules(self):
        Visit = self.env["fleet.workshop.visit"]
        self.assertEqual(Visit.with_user(self.portal_user).search([]), self.visit)
        self.assertFalse(Visit.with_user(self.other_portal_user).search([]))
        with self.assertRaises(AccessError):
            self.visit.with_user(self.other_portal_user).read(["name"])
        with self.assertRaises(AccessError):
            self.visit.with_user(self.portal_user).write({"state": "ready"})
        hidden = self.env["fleet.workshop.visit.update"].create({
            "visit_id": self.visit.id, "title": "Nota interna", "visible_on_portal": False})
        self.assertNotIn(hidden, self.env["fleet.workshop.visit.update"].with_user(
            self.portal_user).search([]))

    def test_portal_pages(self):
        self.env["fleet.workshop.visit.update"].create({
            "visit_id": self.visit.id, "title": "Diagnóstico listo",
            "description": "Se requiere cambio de pastillas."})
        self.env["fleet.workshop.visit.update"].create({
            "visit_id": self.visit.id, "title": "Nota interna secreta", "visible_on_portal": False})
        self.authenticate("cliente1", "cliente1cliente1")
        res = self.url_open("/my/taller")
        self.assertEqual(res.status_code, 200)
        self.assertIn("ABCD12", res.text)
        self.assertIn("Taller Los Andes", res.text)
        res = self.url_open("/my/taller/%s" % self.visit.id)
        self.assertEqual(res.status_code, 200)
        self.assertIn("Vicuña Mackenna 1234", res.text)
        self.assertIn("Diagnóstico listo", res.text)
        self.assertNotIn("Nota interna secreta", res.text)
        res = self.url_open("/my/home")
        self.assertIn("Mis autos en taller", res.text)
        # Otro cliente no puede ver el ingreso
        self.authenticate("cliente2", "cliente2cliente2")
        res = self.url_open("/my/taller/%s" % self.visit.id)
        self.assertNotIn("ABCD12", res.text)

    def test_portal_nav_sections(self):
        self.authenticate("cliente1", "cliente1cliente1")
        res = self.url_open("/my/taller")
        for label in ("Inicio", "Evaluación", "Flota", "En taller", "Facturas",
                      "Gastos", "Casos", "Siniestros"):
            self.assertIn(label, res.text)
        self.assertNotIn(">Dashboard GPS<", res.text)
        self.customer.portal_dashboard_enabled = True
        res = self.url_open("/my/taller")
        self.assertIn(">Dashboard GPS<", res.text)
