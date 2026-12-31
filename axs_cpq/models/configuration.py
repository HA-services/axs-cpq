import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from . import tools

LOCKED = ('confirmed', 'cancelled')


class CpqConfiguration(models.Model):
    _name = 'axcpq.configuration'
    _description = 'Product Configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Reference', default=lambda self: _('New'), readonly=True, copy=False, tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('quoted', 'Quoted'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ], default='draft', required=True, copy=False, tracking=True, index=True)
    template_id = fields.Many2one('axcpq.template', string='Configurable Product', required=True, tracking=True,
                                  domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]")
    template_description = fields.Text(related='template_id.description')
    image_128 = fields.Image(related='template_id.image_128')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    user_id = fields.Many2one('res.users', string='Salesperson', default=lambda self: self.env.user, tracking=True,
                              index=True)
    partner_id = fields.Many2one('res.partner', string='Customer', tracking=True,
                                 compute='_compute_from_order', store=True, readonly=False)
    sale_order_id = fields.Many2one('sale.order', string='Quotation', copy=False, index=True, tracking=True)
    sale_line_id = fields.Many2one('sale.order.line', string='Quotation Line', copy=False, index=True)
    pricelist_id = fields.Many2one('product.pricelist', compute='_compute_from_order', store=True, readonly=False)
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id', store=True)
    quantity = fields.Float(default=1.0, digits='Product Unit of Measure', tracking=True)
    line_ids = fields.One2many('axcpq.configuration.line', 'configuration_id', string='Options', copy=True,
                               compute='_compute_line_ids', store=True, readonly=False)
    operation_ids = fields.One2many('axcpq.configuration.operation', 'configuration_id', string='Operations',
                                    copy=True, compute='_compute_operation_ids', store=True, readonly=False)
    bom_type = fields.Selection([
        ('normal', 'Manufacture'),
        ('phantom', 'Kit'),
    ], string='Bill of Materials', compute='_compute_bom_type', store=True, readonly=False)
    allow_bom_override = fields.Boolean(related='template_id.allow_bom_override')
    note = fields.Text('Notes', help='Added to the description of the quotation line.')

    base_price = fields.Monetary(compute='_compute_prices', store=True)
    component_total = fields.Monetary('Options Total', compute='_compute_prices', store=True)
    markup_amount = fields.Monetary('Markup', compute='_compute_prices', store=True)
    discount_amount = fields.Monetary('Discount', compute='_compute_prices', store=True)
    discount_names = fields.Char('Discounts Applied', compute='_compute_prices', store=True)
    price_unit = fields.Monetary('Unit Price', compute='_compute_prices', store=True, tracking=True)
    amount_total = fields.Monetary('Total', compute='_compute_prices', store=True)

    is_valid = fields.Boolean(compute='_compute_checks')
    issue_text = fields.Text('Issues', compute='_compute_checks')
    stock_short = fields.Boolean('Components Short', compute='_compute_checks')
    check_data = fields.Char(compute='_compute_checks', help='Issues per option and group, for the configurator.')
    summary = fields.Text(compute='_compute_summary')

    product_id = fields.Many2one('product.product', string='Configured Product', copy=False, readonly=True)
    bom_id = fields.Many2one('mrp.bom', string='Bill of Materials Record', copy=False, readonly=True)
    production_ids = fields.One2many('mrp.production', 'axcpq_configuration_id', string='Manufacturing Orders')
    production_count = fields.Integer(compute='_compute_production_count')
    locked = fields.Boolean(compute='_compute_locked')

    # ------------------------------------------------------------------ computes

    @api.depends('sale_order_id')
    def _compute_from_order(self):
        for config in self:
            order = config.sale_order_id
            if order:
                config.partner_id = order.partner_id
                config.pricelist_id = order.pricelist_id

    @api.depends('pricelist_id', 'sale_order_id.currency_id', 'company_id')
    def _compute_currency_id(self):
        for config in self:
            config.currency_id = config.pricelist_id.currency_id or config.sale_order_id.currency_id \
                or config.company_id.currency_id or self.env.company.currency_id

    @api.depends('template_id')
    def _compute_line_ids(self):
        for config in self:
            if config.locked:
                continue
            config.line_ids = [(5, 0, 0)] + [(0, 0, vals) for vals in config._default_line_values()]

    def _default_line_values(self):
        self.ensure_one()
        values = []
        for section in self.template_id.section_ids:
            for option in section.option_ids:
                values.append({
                    'option_id': option.id,
                    'selected': option.mandatory or option.is_default,
                    'qty': option.qty_default or 1.0,
                })
        return values

    @api.depends('template_id', 'line_ids.selected')
    def _compute_operation_ids(self):
        for config in self:
            if config.locked:
                continue
            selected = config.line_ids.filtered('selected').mapped('option_id')
            wanted = config.template_id.operation_ids.filtered(lambda op: not op.option_id or op.option_id in selected)
            commands = [(5, 0, 0)]
            kept = set()
            for line in config.operation_ids:
                if line.source_id and line.source_id not in wanted:
                    continue
                if line.source_id:
                    kept.add(line.source_id.id)
                commands.append((0, 0, line._copy_values()))
            for operation in wanted:
                if operation.id not in kept:
                    commands.append((0, 0, {
                        'source_id': operation.id,
                        'sequence': operation.sequence,
                        'name': operation.name,
                        'workcenter_id': operation.workcenter_id.id,
                        'duration': operation.duration,
                    }))
            config.operation_ids = commands

    @api.depends('template_id.bom_policy', 'line_ids.selected', 'operation_ids')
    def _compute_bom_type(self):
        for config in self:
            if config.locked:
                continue
            policy = config.template_id.bom_policy
            if policy == 'auto':
                assembly = any(line.selected and line.option_id.needs_assembly for line in config.line_ids)
                config.bom_type = 'normal' if assembly or config.operation_ids else 'phantom'
            else:
                config.bom_type = policy or 'normal'

    @api.depends('template_id', 'quantity', 'currency_id', 'line_ids.subtotal', 'line_ids.selected')
    def _compute_prices(self):
        for config in self:
            template = config.template_id
            company = config.company_id or self.env.company
            base = tools.convert(template.base_price, template.currency_id, config.currency_id, company, config)
            components = sum(line.subtotal for line in config.line_ids if line.selected)
            markup = components * (template.markup_percent or 0.0) / 100.0
            gross = base + components + markup
            discount, names = 0.0, []
            for rule in config._applicable_price_rules():
                if rule.discount_type == 'percent':
                    discount += gross * rule.discount_value / 100.0
                else:
                    discount += tools.convert(rule.discount_value, template.currency_id, config.currency_id,
                                              company, config)
                names.append(rule.name)
            discount = min(discount, gross)
            config.base_price = base
            config.component_total = components
            config.markup_amount = markup
            config.discount_amount = discount
            config.discount_names = ', '.join(names)
            config.price_unit = gross - discount
            config.amount_total = (gross - discount) * (config.quantity or 0.0)

    def _applicable_price_rules(self):
        self.ensure_one()
        selected = self.line_ids.filtered('selected').mapped('option_id')
        return self.template_id.price_rule_ids.filtered(
            lambda rule: rule.active and (self.quantity or 0.0) >= rule.min_quantity
            and all(option in selected for option in rule.option_ids))

    @api.depends('line_ids.selected', 'line_ids.qty', 'quantity', 'template_id')
    def _compute_checks(self):
        for config in self:
            result = config._check_configuration()
            config.issue_text = '\n'.join(result['messages'])
            config.is_valid = not result['messages']
            config.stock_short = result['short']
            config.check_data = json.dumps({
                'options': {str(line.option_id.id): issue for line, issue in result['lines'].items()},
                'sections': {str(key): issue for key, issue in result['sections'].items()},
            })

    def _check_configuration(self):
        """Validate the selection: groups, quantities, compatibility rules and stock.

        Returns ``messages`` (blocking issues), ``lines`` (issue per line), ``sections`` (issue per group) and
        ``short`` (a component is short).
        """
        self.ensure_one()
        messages, line_issues, section_issues = [], {}, {}
        lines = self.line_ids
        if not self.template_id:
            return {'messages': [_('Choose a configurable product.')], 'lines': {}, 'sections': {}, 'short': False}
        if (self.quantity or 0.0) <= 0:
            messages.append(_('The quantity must be above zero.'))
        for section in self.template_id.section_ids:
            count = len(lines.filtered(lambda l: l.selected and l.option_id.section_id == section))
            issue = False
            if section.selection == 'single' and count > 1:
                issue = _('Choose only one option.')
            elif (section.required or section.min_select) and count < max(section.min_select, 1):
                issue = _('Choose an option.') if max(section.min_select, 1) == 1 \
                    else _('Choose at least %s options.', section.min_select)
            elif section.max_select and count > section.max_select:
                issue = _('Choose only one option.') if section.max_select == 1 \
                    else _('Choose up to %s options.', section.max_select)
            if issue:
                section_issues[section.id] = issue
                messages.append('%s: %s' % (section.name, issue))
        for line in lines:
            option = line.option_id
            if option.mandatory and not line.selected:
                line_issues[line] = _('Always included.')
                messages.append(_('%s is always included.', option.name))
            if not line.selected:
                continue
            if line.qty <= 0 or line.qty < option.qty_min or (option.qty_max and line.qty > option.qty_max):
                if option.qty_max:
                    issue = _('Quantity from %(min)s to %(max)s.', min=_num(option.qty_min), max=_num(option.qty_max))
                else:
                    issue = _('Quantity of at least %s.', _num(max(option.qty_min, 0.0)) if option.qty_min else '1')
                line_issues[line] = issue
                messages.append('%s: %s' % (option.name, issue))
        selected = lines.filtered('selected').mapped('option_id')
        for rule in self.template_id.rule_ids.filtered('active'):
            if rule.option_id not in selected:
                continue
            if rule.rule_type == 'requires' and not (rule.target_option_ids & selected):
                messages.append(rule._text())
                for line in lines.filtered(lambda l: l.option_id == rule.option_id):
                    line_issues.setdefault(line, rule._text())
            elif rule.rule_type == 'excludes':
                clash = rule.target_option_ids & selected
                if clash:
                    messages.append(rule._text())
                    for line in lines.filtered(lambda l: l.option_id in clash):
                        line_issues.setdefault(line, _('Not compatible with %s.', rule.option_id.name))
        policy = (self.company_id or self.env.company).axcpq_stock_policy
        short = False
        if policy != 'none':
            short_lines = lines.filtered(lambda l: l.selected and l.stock_state == 'short')
            short = bool(short_lines)
            if short and policy == 'block':
                messages.append(_('Not enough stock for: %s.', ', '.join(short_lines.mapped('option_id.name'))))
        return {'messages': messages, 'lines': line_issues, 'sections': section_issues, 'short': short}

    @api.depends('template_id', 'line_ids.selected', 'line_ids.qty', 'note')
    def _compute_summary(self):
        for config in self:
            parts = []
            for line in config.line_ids.filtered('selected'):
                qty = '' if line.qty == 1 else ' x %s' % _num(line.qty)
                parts.append('%s: %s%s' % (line.option_id.section_id.name, line.option_id.name, qty))
            if config.note:
                parts.append(config.note)
            config.summary = '\n'.join(parts)

    def _compute_production_count(self):
        for config in self:
            config.production_count = len(config.production_ids)

    @api.depends('state')
    def _compute_locked(self):
        for config in self:
            config.locked = config.state in LOCKED

    # ------------------------------------------------------------------ ORM

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] in ('/', _('New')):
                vals['name'] = self.env['ir.sequence'].next_by_code('axcpq.configuration') or '/'
        return super().create(vals_list)

    def write(self, vals):
        watched = {'template_id', 'line_ids', 'operation_ids', 'quantity', 'bom_type', 'pricelist_id'}
        if watched & set(vals) and not self.env.context.get('axcpq_sync'):
            for config in self:
                if config.locked:
                    raise UserError(_('%s is confirmed and can no longer be changed. Duplicate it to start a new '
                                      'configuration.', config.name))
        if 'template_id' in vals:
            for config in self:
                if config.sale_line_id and config.template_id.id != vals['template_id']:
                    raise UserError(_('%s is on a quotation: its configurable product cannot be changed.',
                                      config.name))
        return super().write(vals)

    def unlink(self):
        for config in self:
            if config.state != 'draft' and config.sale_line_id:
                raise UserError(_('%s is on a quotation. Remove the quotation line first.', config.name))
            if config.state == 'confirmed':
                raise UserError(_('%s is confirmed and cannot be deleted.', config.name))
        return super().unlink()

    @api.constrains('quantity')
    def _check_quantity(self):
        for config in self:
            if config.quantity <= 0:
                raise ValidationError(_('The quantity must be above zero.'))

    # ------------------------------------------------------------------ actions

    def action_reset(self):
        for config in self:
            if config.locked:
                raise UserError(_('%s is confirmed and can no longer be changed.', config.name))
            config.line_ids = [(5, 0, 0)] + [(0, 0, vals) for vals in config._default_line_values()]
        return True

    def action_add_to_order(self):
        """Create or update the quotation line of the configuration (and the quotation when there is none)."""
        self.ensure_one()
        self._axcpq_check_access('write')
        if self.locked:
            raise UserError(_('%s is confirmed and can no longer be changed.', self.name))
        result = self._check_configuration()
        if result['messages']:
            raise UserError(_('Please correct the configuration first:\n%s', '\n'.join(result['messages'])))
        order = self.sale_order_id
        if order and order.state not in ('draft', 'sent'):
            raise UserError(_('%s is no longer a quotation.', order.name))
        if not order:
            if not self.partner_id:
                raise UserError(_('Choose a customer to create the quotation.'))
            values = {'partner_id': self.partner_id.id, 'company_id': self.company_id.id, 'user_id': self.user_id.id}
            if self.pricelist_id:
                values['pricelist_id'] = self.pricelist_id.id
            order = self.env['sale.order'].with_company(self.company_id).create(values)
            self.with_context(axcpq_sync=True).write({'sale_order_id': order.id})
            if not self.pricelist_id and order.pricelist_id:
                self.with_context(axcpq_sync=True).pricelist_id = order.pricelist_id
        self._sync_product()
        self._sync_bom()
        line_values = {
            'product_id': self.product_id.id,
            'product_uom_qty': self.quantity,
            'name': self._line_description(),
            'price_unit': self.price_unit,
            'axcpq_configuration_id': self.id,
        }
        if self.sale_line_id and self.sale_line_id.order_id == order:
            self.sale_line_id.with_context(axcpq_sync=True).write(line_values)
            self.sale_line_id.price_unit = self.price_unit
        else:
            line_values['order_id'] = order.id
            line = self.env['sale.order.line'].with_context(axcpq_sync=True).create(line_values)
            line.price_unit = self.price_unit
            self.with_context(axcpq_sync=True).write({'sale_line_id': line.id})
        self.with_context(axcpq_sync=True).write({'state': 'quoted'})
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'res_id': order.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
        }

    def _axcpq_check_access(self, operation):
        if hasattr(self, 'check_access'):
            self.check_access(operation)
        else:
            self.check_access_rights(operation)
            self.check_access_rule(operation)

    def _line_description(self):
        self.ensure_one()
        name = '%s (%s)' % (self.template_id.product_tmpl_id.name, self.name)
        return '%s\n%s' % (name, self.summary) if self.summary else name

    def _sync_product(self):
        """Create or update the product that represents this configuration (one per configuration)."""
        self.ensure_one()
        base = self.template_id.product_tmpl_id.sudo()
        type_values = tools.storable_values(self.env) if self.bom_type == 'normal' else tools.consumable_values(self.env)
        values = dict(type_values, **{
            'name': '%s (%s)' % (base.name, self.name),
            'default_code': self.name,
            'list_price': tools.convert(self.price_unit, self.currency_id, base.currency_id,
                                        self.company_id, self),
            'description_sale': self.summary or False,
            'sale_ok': True,
            'purchase_ok': False,
            'categ_id': base.categ_id.id,
            'uom_id': base.uom_id.id,
            'taxes_id': [(6, 0, base.taxes_id.ids)],
            'company_id': self.company_id.id,
            'axcpq_configuration_id': self.id,
        })
        if 'uom_po_id' in base._fields:
            values['uom_po_id'] = base.uom_po_id.id
        if 'invoice_policy' in base._fields:
            values['invoice_policy'] = base.invoice_policy
        if 'route_ids' in base._fields:
            values['route_ids'] = [(6, 0, [])]
        Product = self.env['product.template'].sudo().with_company(self.company_id)
        if self.product_id:
            self.product_id.product_tmpl_id.sudo().write(values)
        else:
            values['image_1920'] = base.image_1920
            template = Product.create(values)
            self.with_context(axcpq_sync=True).sudo().write({'product_id': template.product_variant_id.id})

    def _sync_bom(self):
        """Create or update the bill of materials of the configured product."""
        self.ensure_one()
        lines = [(5, 0, 0)]
        for line in self.line_ids.filtered(lambda l: l.selected and not tools.is_service(l.product_id)):
            lines.append((0, 0, {'product_id': line.product_id.id, 'product_qty': line.qty}))
        operations = [(5, 0, 0)]
        if self.bom_type == 'normal':
            for operation in self.operation_ids:
                operations.append((0, 0, {
                    'name': operation.name,
                    'sequence': operation.sequence,
                    'workcenter_id': operation.workcenter_id.id,
                    'time_mode': 'manual',
                    'time_cycle_manual': operation.duration,
                }))
        values = {
            'product_tmpl_id': self.product_id.product_tmpl_id.id,
            'product_id': self.product_id.id,
            'product_qty': 1.0,
            'type': self.bom_type,
            'code': self.name,
            'company_id': self.company_id.id,
            'bom_line_ids': lines,
            'operation_ids': operations,
        }
        Bom = self.env['mrp.bom'].sudo().with_company(self.company_id)
        if self.bom_id:
            self.bom_id.sudo().write(values)
        else:
            bom = Bom.create(values)
            self.with_context(axcpq_sync=True).sudo().write({'bom_id': bom.id})

    def _on_order_confirmed(self):
        """Lock the configurations of a confirmed order and create their manufacturing orders."""
        auto_confirm = {}
        for config in self:
            config.with_context(axcpq_sync=True).sudo().write({'state': 'confirmed'})
            if config.bom_type != 'normal' or not config.template_id.auto_create_mo or config.production_ids:
                continue
            line = config.sale_line_id
            values = {
                'product_id': config.product_id.id,
                'bom_id': config.bom_id.id,
                'product_qty': line.product_uom_qty if line else config.quantity,
                'origin': line.order_id.name if line else config.name,
                'company_id': config.company_id.id,
                'axcpq_configuration_id': config.id,
            }
            if 'user_id' in self.env['mrp.production']._fields:
                values['user_id'] = False
            production = self.env['mrp.production'].sudo().with_company(config.company_id).create(values)
            confirm = auto_confirm.setdefault(config.company_id.id, config.company_id.axcpq_confirm_mo)
            if confirm:
                production.action_confirm()
            config.message_post(body=_('Manufacturing order %s created.', production.name))

    def _on_order_cancelled(self):
        for config in self:
            productions = config.production_ids.filtered(lambda p: p.state in ('draft', 'confirmed'))
            if productions:
                productions.sudo().action_cancel()
            config.with_context(axcpq_sync=True).sudo().write({'state': 'cancelled'})

    def _on_order_draft(self):
        self.with_context(axcpq_sync=True).sudo().write({'state': 'quoted'})

    def action_open_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
        }

    def action_view_productions(self):
        self.ensure_one()
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Manufacturing Orders'),
            'res_model': 'mrp.production',
            'domain': [('axcpq_configuration_id', '=', self.id)],
            'view_mode': 'list,form',
            'views': [(False, 'list'), (False, 'form')],
        }
        if len(self.production_ids) == 1:
            action.update(res_id=self.production_ids.id, view_mode='form', views=[(False, 'form')])
        return action

    def action_print_summary(self):
        return self.env.ref('axs_cpq.action_report_configuration').report_action(self, config=False)


def _num(value):
    return ('%f' % value).rstrip('0').rstrip('.')


class CpqConfigurationLine(models.Model):
    _name = 'axcpq.configuration.line'
    _description = 'Product Configuration Option'
    _order = 'section_sequence, section_id, option_sequence, id'

    configuration_id = fields.Many2one('axcpq.configuration', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='configuration_id.company_id')
    currency_id = fields.Many2one(related='configuration_id.currency_id')
    option_id = fields.Many2one('axcpq.option', required=True, ondelete='cascade')
    section_id = fields.Many2one(related='option_id.section_id', store=True)
    section_sequence = fields.Integer('Group Sequence', related='option_id.section_id.sequence', store=True)
    option_sequence = fields.Integer('Option Sequence', related='option_id.sequence', store=True)
    product_id = fields.Many2one(related='option_id.product_id', store=True)
    name = fields.Char(related='option_id.name')
    description = fields.Char(related='option_id.description')
    mandatory = fields.Boolean(related='option_id.mandatory')
    qty_editable = fields.Boolean(related='option_id.qty_editable')
    section_name = fields.Char('Group Name', related='option_id.section_id.name')
    section_help = fields.Text(related='option_id.section_id.help')
    section_required = fields.Boolean(compute='_compute_section_info')
    section_single = fields.Boolean(compute='_compute_section_info')
    section_key = fields.Char(compute='_compute_section_info')
    option_ref = fields.Integer(compute='_compute_section_info')
    section_ref = fields.Integer(compute='_compute_section_info')
    selected = fields.Boolean()
    qty = fields.Float('Quantity', default=1.0, digits='Product Unit of Measure')
    unit_price = fields.Monetary(compute='_compute_unit_price', store=True)
    subtotal = fields.Monetary(compute='_compute_subtotal', store=True)
    price_label = fields.Char(compute='_compute_labels')
    stock_state = fields.Selection([('ok', 'Available'), ('short', 'Short'), ('none', 'Not tracked')],
                                   compute='_compute_stock')
    stock_label = fields.Char('Stock', compute='_compute_stock')
    issue = fields.Char(compute='_compute_issue')
    section_issue = fields.Char(compute='_compute_issue')

    @api.depends('option_id', 'option_id.section_id', 'option_id.section_id.selection', 'option_id.section_id.required',
                 'option_id.section_id.min_select')
    def _compute_section_info(self):
        for line in self:
            section = line.option_id.section_id
            line.section_required = section.required or section.min_select > 0
            line.section_single = section.selection == 'single'
            line.section_key = '%s-%s' % (section.sequence, section.id or section._origin.id or 0)
            line.option_ref = line.option_id.id or line.option_id._origin.id
            line.section_ref = section.id or section._origin.id

    @api.depends('option_id', 'qty', 'configuration_id.pricelist_id', 'configuration_id.quantity',
                 'configuration_id.currency_id')
    def _compute_unit_price(self):
        for line in self:
            option, config = line.option_id, line.configuration_id
            company = config.company_id or self.env.company
            if not option or option.price_mode == 'free':
                line.unit_price = 0.0
            elif option.price_mode == 'fixed':
                line.unit_price = tools.convert(option.fixed_price, option.currency_id, config.currency_id,
                                                company, line)
            else:
                quantity = (line.qty or 1.0) * (config.quantity or 1.0)
                line.unit_price = tools.product_price(option.product_id, quantity, config.pricelist_id,
                                                      config.currency_id, company)

    @api.depends('unit_price', 'qty', 'selected')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.unit_price * line.qty if line.selected else 0.0

    @api.depends('unit_price', 'qty', 'option_id.price_mode', 'currency_id')
    def _compute_labels(self):
        for line in self:
            if line.option_id.price_mode == 'free':
                line.price_label = _('Included')
            else:
                line.price_label = tools.money(self.env, line.unit_price * (line.qty or 1.0), line.currency_id)

    @api.depends('product_id', 'qty', 'configuration_id.quantity', 'selected')
    def _compute_stock(self):
        for line in self:
            product = line.product_id
            if not product or not tools.is_storable(product):
                line.stock_state = 'none'
                line.stock_label = False
                continue
            company = line.configuration_id.company_id or self.env.company
            free = product.with_company(company).free_qty
            need = (line.qty or 0.0) * (line.configuration_id.quantity or 0.0)
            line.stock_state = 'ok' if free >= need else 'short'
            line.stock_label = _('%s in stock', _num(free))

    @api.depends('selected', 'qty', 'configuration_id.line_ids.selected', 'configuration_id.line_ids.qty')
    def _compute_issue(self):
        results = {}
        for line in self:
            config = line.configuration_id
            if config not in results:
                results[config] = config._check_configuration() if config.template_id else \
                    {'lines': {}, 'sections': {}}
            result = results[config]
            line.issue = result['lines'].get(line, False)
            line.section_issue = result['sections'].get(line.option_id.section_id.id, False)

    def write(self, vals):
        if not self.env.context.get('axcpq_sync') and any(line.configuration_id.locked for line in self):
            raise UserError(_('This configuration is confirmed and can no longer be changed.'))
        return super().write(vals)


class CpqConfigurationOperation(models.Model):
    _name = 'axcpq.configuration.operation'
    _description = 'Product Configuration Operation'
    _order = 'sequence, id'

    configuration_id = fields.Many2one('axcpq.configuration', required=True, ondelete='cascade', index=True)
    source_id = fields.Many2one('axcpq.operation', ondelete='set null')
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True)
    workcenter_id = fields.Many2one('mrp.workcenter', string='Work Center', required=True)
    duration = fields.Float('Duration (minutes)', default=60.0)

    def _copy_values(self):
        self.ensure_one()
        return {
            'source_id': self.source_id.id,
            'sequence': self.sequence,
            'name': self.name,
            'workcenter_id': self.workcenter_id.id,
            'duration': self.duration,
        }
