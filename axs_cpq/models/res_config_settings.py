from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    axcpq_stock_policy = fields.Selection(related='company_id.axcpq_stock_policy', readonly=False)
    axcpq_confirm_mo = fields.Boolean(related='company_id.axcpq_confirm_mo', readonly=False)
