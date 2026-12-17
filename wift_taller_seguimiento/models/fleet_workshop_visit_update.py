from odoo import api, fields, models

from .fleet_workshop_visit import WORKSHOP_STATES


class FleetWorkshopVisitUpdate(models.Model):
    _name = "fleet.workshop.visit.update"
    _description = "Actualización de ingreso a taller"
    _order = "date desc, id desc"

    visit_id = fields.Many2one(
        "fleet.workshop.visit", string="Ingreso a taller", required=True,
        ondelete="cascade", index=True)
    partner_id = fields.Many2one(related="visit_id.partner_id", store=True, index=True)
    company_id = fields.Many2one(related="visit_id.company_id", store=True)
    date = fields.Datetime(string="Fecha", required=True, default=fields.Datetime.now)
    title = fields.Char(string="Título", required=True)
    description = fields.Text(string="Detalle")
    state = fields.Selection(
        WORKSHOP_STATES, string="Estado",
        default=lambda self: self.env.context.get("default_state"))
    is_state_change = fields.Boolean(string="Cambio de estado", readonly=True)
    visible_on_portal = fields.Boolean(string="Visible para el cliente", default=True)
    attachment_ids = fields.Many2many(
        "ir.attachment", string="Fotos / adjuntos",
        help="Fotos del vehículo o documentos que el cliente podrá ver en el portal.")
    author_id = fields.Many2one(
        "res.users", string="Autor", default=lambda self: self.env.user, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        updates = super().create(vals_list)
        # Las fotos deben ser accesibles por el cliente desde el portal.
        updates.attachment_ids.sudo().generate_access_token()
        for update in updates.filtered(
                lambda u: u.visible_on_portal and not u.is_state_change):
            update.visit_id.message_post(
                body=update.description or update.title,
                subject=update.title,
                subtype_xmlid="wift_taller_seguimiento.mt_workshop_update",
                attachment_ids=update.attachment_ids.ids,
            )
        return updates

    def write(self, vals):
        res = super().write(vals)
        if "attachment_ids" in vals:
            self.attachment_ids.sudo().generate_access_token()
        return res
