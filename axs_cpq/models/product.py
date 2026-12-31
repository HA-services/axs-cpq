from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    axcpq_configuration_id = fields.Many2one('axcpq.configuration', string='Product Configuration', copy=False,
                                             index=True, readonly=True)
