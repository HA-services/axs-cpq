from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    axcpq_configuration_ids = fields.One2many('axcpq.configuration', 'sale_order_id', string='Configurations')
    axcpq_configuration_count = fields.Integer(compute='_compute_axcpq_counts')
    axcpq_production_count = fields.Integer(compute='_compute_axcpq_counts')

    @api.depends('axcpq_configuration_ids')
    def _compute_axcpq_counts(self):
        for order in self:
            configs = order.axcpq_configuration_ids
            order.axcpq_configuration_count = len(configs)
            order.axcpq_production_count = len(configs.sudo().production_ids)

    def _axcpq_lines(self):
        return self.order_line.filtered('axcpq_configuration_id')

    def action_confirm(self):
        for order in self:
            for line in order._axcpq_lines():
                config = line.axcpq_configuration_id
                result = config._check_configuration()
                if result['messages']:
                    raise UserError(_('%(config)s cannot be confirmed:\n%(issues)s',
                                      config=config.name, issues='\n'.join(result['messages'])))
        res = super().action_confirm()
        self._axcpq_lines().mapped('axcpq_configuration_id')._on_order_confirmed()
        return res

    def _action_cancel(self):
        res = super()._action_cancel()
        self._axcpq_lines().mapped('axcpq_configuration_id')._on_order_cancelled()
        return res

    def action_draft(self):
        res = super().action_draft()
        self._axcpq_lines().mapped('axcpq_configuration_id')._on_order_draft()
        return res

    def action_axcpq_configure(self):
        self.ensure_one()
        if self.state not in ('draft', 'sent'):
            raise UserError(_('Products can only be configured on quotations.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Configure Product'),
            'res_model': 'axcpq.configuration',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
            'context': {
                'default_sale_order_id': self.id,
                'default_company_id': self.company_id.id,
                'default_user_id': self.user_id.id or self.env.uid,
            },
        }

    def action_axcpq_view_configurations(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('axs_cpq.action_axcpq_configuration')
        action['domain'] = [('sale_order_id', '=', self.id)]
        action['context'] = {'default_sale_order_id': self.id}
        return action

    def action_axcpq_view_productions(self):
        self.ensure_one()
        productions = self.axcpq_configuration_ids.production_ids
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Manufacturing Orders'),
            'res_model': 'mrp.production',
            'domain': [('id', 'in', productions.ids)],
            'view_mode': 'list,form',
            'views': [(False, 'list'), (False, 'form')],
        }
        if len(productions) == 1:
            action.update(res_id=productions.id, view_mode='form', views=[(False, 'form')])
        return action


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    axcpq_configuration_id = fields.Many2one('axcpq.configuration', string='Product Configuration', copy=False,
                                             index=True, readonly=True)

    @api.depends('axcpq_configuration_id.price_unit')
    def _compute_price_unit(self):
        configured = self.filtered('axcpq_configuration_id')
        super(SaleOrderLine, self - configured)._compute_price_unit()
        for line in configured:
            line.price_unit = line.axcpq_configuration_id.price_unit

    def write(self, vals):
        res = super().write(vals)
        if 'product_uom_qty' in vals and not self.env.context.get('axcpq_sync'):
            for line in self.filtered('axcpq_configuration_id'):
                config = line.axcpq_configuration_id
                if config.state == 'quoted' and line.product_uom_qty > 0 \
                        and config.quantity != line.product_uom_qty:
                    config.with_context(axcpq_sync=True).quantity = line.product_uom_qty
                    line.with_context(axcpq_sync=True).price_unit = config.price_unit
        return res

    def unlink(self):
        configs = self.mapped('axcpq_configuration_id')
        res = super().unlink()
        for config in configs.exists():
            if config.state == 'quoted':
                config.with_context(axcpq_sync=True).write(
                    {'state': 'draft', 'sale_line_id': False, 'sale_order_id': False})
        return res

    def action_axcpq_reconfigure(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'axcpq.configuration',
            'res_id': self.axcpq_configuration_id.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
        }
