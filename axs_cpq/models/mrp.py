from odoo import fields, models


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    axcpq_configuration_id = fields.Many2one('axcpq.configuration', string='Product Configuration', copy=False,
                                             index=True, readonly=True)

    def action_axcpq_open_configuration(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'axcpq.configuration',
            'res_id': self.axcpq_configuration_id.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
        }
