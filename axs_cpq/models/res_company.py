from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    axcpq_stock_policy = fields.Selection([
        ('none', 'No stock check'),
        ('warn', 'Show shortages'),
        ('block', 'Block quotations with shortages'),
    ], string='CPQ Stock Check', default='warn')
    axcpq_confirm_mo = fields.Boolean('Confirm CPQ Manufacturing Orders', default=True)
