from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_workshop = fields.Boolean(
        string="Es taller",
        help="Marca este contacto como taller mecánico. Su dirección se mostrará "
             "a los clientes cuando su vehículo esté ingresado allí.",
    )
    workshop_opening_hours = fields.Char(string="Horario de atención")

    portal_dashboard_enabled = fields.Boolean(
        string="Dashboard en portal",
        help="Muestra la sección Dashboard en el menú del portal para este cliente.",
    )
