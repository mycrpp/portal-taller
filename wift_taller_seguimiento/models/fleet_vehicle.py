from odoo import api, fields, models


class FleetVehicle(models.Model):
    _inherit = "fleet.vehicle"

    workshop_visit_ids = fields.One2many(
        "fleet.workshop.visit", "vehicle_id", string="Ingresos a taller")
    workshop_visit_count = fields.Integer(compute="_compute_workshop_visit_count")
    current_workshop_visit_id = fields.Many2one(
        "fleet.workshop.visit", compute="_compute_workshop_visit_count",
        string="Ingreso a taller en curso")

    @api.depends("workshop_visit_ids.state")
    def _compute_workshop_visit_count(self):
        for vehicle in self:
            visits = vehicle.workshop_visit_ids
            vehicle.workshop_visit_count = len(visits)
            open_visits = visits.filtered(lambda v: v.state not in ("delivered", "cancelled"))
            vehicle.current_workshop_visit_id = open_visits[:1]

    def action_view_workshop_visits(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "wift_taller_seguimiento.action_fleet_workshop_visit")
        action["domain"] = [("vehicle_id", "=", self.id)]
        action["context"] = {"default_vehicle_id": self.id}
        return action
