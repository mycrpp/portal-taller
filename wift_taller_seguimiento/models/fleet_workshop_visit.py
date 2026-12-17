from urllib.parse import quote_plus

from odoo import _, api, fields, models
from odoo.exceptions import UserError

# Orden del flujo de reparación. El porcentaje se usa en la barra de progreso del portal.
WORKSHOP_STATES = [
    ("scheduled", "Agendado"),
    ("received", "Recibido en taller"),
    ("diagnosis", "En diagnóstico"),
    ("waiting_approval", "Esperando aprobación"),
    ("waiting_parts", "Esperando repuestos"),
    ("in_repair", "En reparación"),
    ("quality_check", "Control de calidad"),
    ("ready", "Listo para retiro"),
    ("delivered", "Entregado"),
    ("cancelled", "Cancelado"),
]
STATE_PROGRESS = {
    "scheduled": 0,
    "received": 10,
    "diagnosis": 25,
    "waiting_approval": 35,
    "waiting_parts": 45,
    "in_repair": 60,
    "quality_check": 80,
    "ready": 95,
    "delivered": 100,
    "cancelled": 0,
}
# Pasos que se muestran en la línea de tiempo del portal (los estados de espera
# se muestran como avisos y no como pasos).
PORTAL_STEPS = ["received", "diagnosis", "in_repair", "quality_check", "ready", "delivered"]


class FleetWorkshopVisit(models.Model):
    _name = "fleet.workshop.visit"
    _description = "Ingreso de vehículo a taller"
    _inherit = ["portal.mixin", "mail.thread", "mail.activity.mixin"]
    _order = "date_in desc, id desc"
    _check_company_auto = True

    name = fields.Char(
        string="Referencia", required=True, copy=False, readonly=True,
        default=lambda self: _("Nuevo"))
    company_id = fields.Many2one(
        "res.company", string="Compañía", required=True,
        default=lambda self: self.env.company)
    vehicle_id = fields.Many2one(
        "fleet.vehicle", string="Vehículo", required=True, tracking=True,
        check_company=True, index=True)
    license_plate = fields.Char(related="vehicle_id.license_plate", string="Patente")
    vehicle_model_id = fields.Many2one(related="vehicle_id.model_id", string="Modelo")
    partner_id = fields.Many2one(
        "res.partner", string="Cliente", required=True, tracking=True, index=True,
        compute="_compute_partner_id", store=True, readonly=False, precompute=True,
        help="Cliente que podrá ver este ingreso en el portal (incluidos sus contactos).")
    workshop_id = fields.Many2one(
        "res.partner", string="Taller", required=True, tracking=True,
        domain=[("is_workshop", "=", True)])
    workshop_address = fields.Char(
        string="Dirección del taller", compute="_compute_workshop_address")
    workshop_phone = fields.Char(related="workshop_id.phone", string="Teléfono del taller")
    workshop_maps_url = fields.Char(compute="_compute_workshop_address")
    workshop_maps_embed_url = fields.Char(compute="_compute_workshop_address")
    state = fields.Selection(
        WORKSHOP_STATES, string="Estado", required=True, default="received",
        tracking=True, index=True)
    progress = fields.Integer(string="Avance (%)", compute="_compute_progress")
    date_in = fields.Datetime(
        string="Fecha de ingreso", required=True, default=fields.Datetime.now, tracking=True)
    date_estimated = fields.Datetime(string="Entrega estimada", tracking=True)
    date_out = fields.Datetime(string="Fecha de entrega", tracking=True, copy=False)
    odometer = fields.Float(string="Kilometraje al ingreso")
    reason = fields.Text(string="Motivo del ingreso")
    user_id = fields.Many2one(
        "res.users", string="Responsable", default=lambda self: self.env.user, tracking=True)
    update_ids = fields.One2many(
        "fleet.workshop.visit.update", "visit_id", string="Actualizaciones")
    portal_update_ids = fields.One2many(
        "fleet.workshop.visit.update", "visit_id",
        domain=[("visible_on_portal", "=", True)], string="Actualizaciones visibles")
    last_update_date = fields.Datetime(
        string="Última actualización", compute="_compute_last_update", store=True)

    @api.depends("vehicle_id")
    def _compute_partner_id(self):
        for visit in self:
            if visit.vehicle_id and not visit.partner_id:
                driver = visit.vehicle_id.driver_id
                visit.partner_id = driver.commercial_partner_id if driver else False

    @api.depends(
        "workshop_id.street", "workshop_id.street2", "workshop_id.city",
        "workshop_id.state_id", "workshop_id.country_id")
    def _compute_workshop_address(self):
        for visit in self:
            w = visit.workshop_id
            parts = [w.street, w.street2, w.city, w.state_id.name, w.country_id.name]
            address = ", ".join(p for p in parts if p)
            visit.workshop_address = address
            query = quote_plus(address or w.name or "")
            visit.workshop_maps_url = (
                "https://www.google.com/maps/search/?api=1&query=%s" % query if query else False)
            visit.workshop_maps_embed_url = (
                "https://maps.google.com/maps?q=%s&output=embed" % query if query else False)

    @api.depends("state")
    def _compute_progress(self):
        for visit in self:
            visit.progress = STATE_PROGRESS.get(visit.state, 0)

    @api.depends("update_ids.date")
    def _compute_last_update(self):
        for visit in self:
            visit.last_update_date = max(visit.update_ids.mapped("date"), default=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Nuevo")) == _("Nuevo"):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "fleet.workshop.visit") or _("Nuevo")
        visits = super().create(vals_list)
        for visit in visits:
            visit._add_state_update()
            visit._subscribe_customer()
        return visits

    def write(self, vals):
        if vals.get("state") == "delivered" and "date_out" not in vals:
            vals["date_out"] = fields.Datetime.now()
        res = super().write(vals)
        if "state" in vals:
            for visit in self:
                visit._add_state_update()
        if "partner_id" in vals:
            self._subscribe_customer()
        return res

    def _subscribe_customer(self):
        for visit in self.filtered("partner_id"):
            visit.message_subscribe(partner_ids=visit.partner_id.ids)

    def _add_state_update(self):
        """Registra automáticamente una actualización visible cuando cambia el estado."""
        self.ensure_one()
        label = dict(self._fields["state"].selection).get(self.state)
        self.env["fleet.workshop.visit.update"].create({
            "visit_id": self.id,
            "title": label,
            "state": self.state,
            "is_state_change": True,
        })

    # Botones de estado -------------------------------------------------------
    def _set_state(self, state):
        if self.filtered(lambda v: v.state in ("delivered", "cancelled")) and state != "received":
            raise UserError(_("No se puede cambiar el estado de un ingreso cerrado."))
        self.write({"state": state})

    def action_received(self):
        self.write({"state": "received"})

    def action_diagnosis(self):
        self._set_state("diagnosis")

    def action_waiting_approval(self):
        self._set_state("waiting_approval")

    def action_waiting_parts(self):
        self._set_state("waiting_parts")

    def action_in_repair(self):
        self._set_state("in_repair")

    def action_quality_check(self):
        self._set_state("quality_check")

    def action_ready(self):
        self._set_state("ready")

    def action_delivered(self):
        self._set_state("delivered")

    def action_cancel(self):
        self._set_state("cancelled")

    # Portal ------------------------------------------------------------------
    def _compute_access_url(self):
        super()._compute_access_url()
        for visit in self:
            visit.access_url = "/my/taller/%s" % visit.id

    def _get_portal_steps(self):
        """Pasos para la línea de tiempo: [(clave, etiqueta, 'done'|'current'|'todo')]."""
        self.ensure_one()
        labels = dict(WORKSHOP_STATES)
        current_progress = STATE_PROGRESS.get(self.state, 0)
        steps = []
        for key in PORTAL_STEPS:
            step_progress = STATE_PROGRESS[key]
            if self.state == key:
                status = "current"
            elif step_progress < current_progress:
                status = "done"
            else:
                status = "todo"
            steps.append((key, labels[key], status))
        return steps

    def _get_report_base_filename(self):
        self.ensure_one()
        return "Ingreso a taller - %s" % self.name

    def action_preview_visit(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "target": "self",
            "url": self.get_portal_url(),
        }
