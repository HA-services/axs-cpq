from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .tools import count_by


class CpqTemplate(models.Model):
    _name = 'axcpq.template'
    _description = 'CPQ Template'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence, name, id'

    name = fields.Char(required=True, translate=True, tracking=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    product_tmpl_id = fields.Many2one(
        'product.template', string='Product', required=True, tracking=True,
        help='Configured products copy the name, category, unit, taxes and image of this product.')
    image_128 = fields.Image(related='product_tmpl_id.image_128')
    description = fields.Text(translate=True, help='Shown to the salesperson at the top of the configurator.')
    section_ids = fields.One2many('axcpq.section', 'template_id', string='Option Groups', copy=True)
    option_ids = fields.One2many('axcpq.option', 'template_id', string='Options')
    rule_ids = fields.One2many('axcpq.rule', 'template_id', string='Compatibility Rules', copy=False)
    price_rule_ids = fields.One2many('axcpq.price.rule', 'template_id', string='Price Rules', copy=False)
    operation_ids = fields.One2many('axcpq.operation', 'template_id', string='Operations', copy=False)
    base_price = fields.Monetary(
        currency_field='currency_id', tracking=True,
        help='Fixed price of the configured product before its options.')
    markup_percent = fields.Float(
        'Markup (%)', tracking=True, help='Added on top of the price of the options.')
    bom_policy = fields.Selection([
        ('normal', 'Manufacture'),
        ('phantom', 'Kit'),
        ('auto', 'Decide from the selection'),
    ], string='Bill of Materials', default='normal', required=True, tracking=True,
        help='Manufacture: a manufacturing bill of materials and a manufacturing order. Kit: the components are '
             'delivered directly. Decide from the selection: manufacture when an option needs assembly or an '
             'operation applies, otherwise a kit.')
    allow_bom_override = fields.Boolean(
        'Salespeople Can Change the Type', help='Allow changing manufacture or kit on each configuration.')
    auto_create_mo = fields.Boolean(
        'Create Manufacturing Orders', default=True,
        help='Create a manufacturing order for each configured product when the quotation is confirmed.')
    configuration_count = fields.Integer(compute='_compute_configuration_count')
    option_count = fields.Integer(compute='_compute_option_count')

    @api.depends('company_id')
    def _compute_currency_id(self):
        for template in self:
            template.currency_id = (template.company_id or self.env.company).currency_id

    def _compute_configuration_count(self):
        counts = count_by(self.env['axcpq.configuration'], [('template_id', 'in', self.ids)], 'template_id')
        for template in self:
            template.configuration_count = counts.get(template.id, 0)

    @api.depends('option_ids')
    def _compute_option_count(self):
        for template in self:
            template.option_count = len(template.option_ids)

    @api.constrains('markup_percent', 'base_price')
    def _check_amounts(self):
        for template in self:
            if template.markup_percent < 0 or template.base_price < 0:
                raise ValidationError(_('The base price and the markup cannot be negative.'))

    def copy_data(self, default=None):
        vals_list = super().copy_data(default)
        for template, vals in zip(self, vals_list):
            if 'name' not in (default or {}):
                vals['name'] = _('%s (copy)', template.name)
        return vals_list

    def copy(self, default=None):
        """Sections and options are copied with the template; rules then follow the copied options."""
        new = super().copy(default)
        for old, target in zip(self, new):
            mapping = {}
            for old_section, new_section in zip(old.section_ids, target.section_ids):
                for old_option, new_option in zip(old_section.option_ids, new_section.option_ids):
                    mapping[old_option.id] = new_option.id
            for rule in old.rule_ids:
                rule.copy({
                    'template_id': target.id,
                    'option_id': mapping[rule.option_id.id],
                    'target_option_ids': [(6, 0, [mapping[o.id] for o in rule.target_option_ids])],
                })
            for rule in old.price_rule_ids:
                rule.copy({'template_id': target.id,
                           'option_ids': [(6, 0, [mapping[o.id] for o in rule.option_ids])]})
            for operation in old.operation_ids:
                operation.copy({'template_id': target.id,
                                'option_id': mapping.get(operation.option_id.id, False)})
        return new

    def action_view_configurations(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('axs_cpq.action_axcpq_configuration')
        action['domain'] = [('template_id', '=', self.id)]
        action['context'] = {'default_template_id': self.id}
        return action

    def action_configure(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'axcpq.configuration',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
            'context': {'default_template_id': self.id},
        }


class CpqSection(models.Model):
    _name = 'axcpq.section'
    _description = 'CPQ Option Group'
    _order = 'sequence, id'

    template_id = fields.Many2one('axcpq.template', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    selection = fields.Selection([
        ('single', 'Choose one'),
        ('multiple', 'Choose several'),
    ], default='single', required=True)
    required = fields.Boolean(help='At least one option of this group must be chosen.')
    min_select = fields.Integer('Minimum Choices', help='0 means no minimum.')
    max_select = fields.Integer('Maximum Choices', help='0 means no maximum.')
    help = fields.Text('Help', translate=True)
    option_ids = fields.One2many('axcpq.option', 'section_id', string='Options', copy=True)

    @api.constrains('min_select', 'max_select', 'selection')
    def _check_limits(self):
        for section in self:
            if section.min_select < 0 or section.max_select < 0:
                raise ValidationError(_('Choice limits cannot be negative.'))
            if section.max_select and section.min_select > section.max_select:
                raise ValidationError(_('%s: the minimum number of choices is above the maximum.', section.name))
            if section.selection == 'single' and section.min_select > 1:
                raise ValidationError(_('%s: a group with one choice cannot require more.', section.name))


class CpqOption(models.Model):
    _name = 'axcpq.option'
    _description = 'CPQ Option'
    _order = 'sequence, id'

    section_id = fields.Many2one('axcpq.section', string='Group', required=True, ondelete='cascade', index=True)
    template_id = fields.Many2one(related='section_id.template_id', store=True, index=True)
    company_id = fields.Many2one(related='template_id.company_id')
    currency_id = fields.Many2one(related='template_id.currency_id')
    name = fields.Char(compute='_compute_name', store=True, readonly=False, required=True, translate=True,
                       precompute=True)
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one('product.product', string='Component', required=True)
    image_128 = fields.Image(related='product_id.image_128')
    description = fields.Char(translate=True)
    mandatory = fields.Boolean(help='Always included and cannot be removed.')
    is_default = fields.Boolean('Selected by Default')
    qty_default = fields.Float('Default Quantity', default=1.0, digits='Product Unit of Measure')
    qty_min = fields.Float('Minimum Quantity', default=1.0, digits='Product Unit of Measure')
    qty_max = fields.Float('Maximum Quantity', digits='Product Unit of Measure', help='0 means no maximum.')
    qty_editable = fields.Boolean('Quantity Can Be Changed')
    price_mode = fields.Selection([
        ('product', 'Product price'),
        ('fixed', 'Fixed price'),
        ('free', 'Included'),
    ], string='Price', default='product', required=True,
        help='Product price follows the pricelist of the quotation.')
    fixed_price = fields.Monetary(currency_field='currency_id')
    needs_assembly = fields.Boolean(
        help='With the "Decide from the selection" policy, choosing this option makes a manufactured product.')

    @api.depends('product_id')
    def _compute_name(self):
        for option in self:
            if option.product_id and not option.name:
                option.name = option.product_id.name

    @api.constrains('qty_default', 'qty_min', 'qty_max', 'fixed_price')
    def _check_quantities(self):
        for option in self:
            if option.qty_min < 0 or option.qty_max < 0 or option.qty_default <= 0 or option.fixed_price < 0:
                raise ValidationError(_('%s: quantities and prices cannot be negative and the default quantity '
                                        'must be above zero.', option.name))
            if option.qty_max and option.qty_min > option.qty_max:
                raise ValidationError(_('%s: the minimum quantity is above the maximum.', option.name))
            if option.qty_default < option.qty_min or (option.qty_max and option.qty_default > option.qty_max):
                raise ValidationError(_('%s: the default quantity must be between the minimum and the maximum.',
                                        option.name))

    @api.depends('name', 'section_id.name')
    def _compute_display_name(self):
        for option in self:
            option.display_name = '%s: %s' % (option.section_id.name, option.name) if option.section_id \
                else option.name

    def name_get(self):
        return [(option.id, '%s: %s' % (option.section_id.name, option.name) if option.section_id else option.name)
                for option in self]


class CpqRule(models.Model):
    _name = 'axcpq.rule'
    _description = 'CPQ Compatibility Rule'
    _order = 'sequence, id'

    template_id = fields.Many2one('axcpq.template', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    rule_type = fields.Selection([
        ('requires', 'Requires one of'),
        ('excludes', 'Is not compatible with'),
    ], string='Rule', default='excludes', required=True)
    option_id = fields.Many2one('axcpq.option', string='When Selected', required=True, ondelete='cascade',
                                domain="[('template_id', '=', template_id)]")
    target_option_ids = fields.Many2many('axcpq.option', 'axcpq_rule_target_rel', 'rule_id', 'option_id',
                                         string='Options', required=True,
                                         domain="[('template_id', '=', template_id), ('id', '!=', option_id)]")
    message = fields.Char(translate=True, help='Shown to the salesperson; leave empty for an automatic text.')

    @api.constrains('option_id', 'target_option_ids', 'template_id')
    def _check_options(self):
        for rule in self:
            options = rule.option_id | rule.target_option_ids
            if any(option.template_id != rule.template_id for option in options):
                raise ValidationError(_('Rules can only use options of their own template.'))
            if rule.option_id in rule.target_option_ids:
                raise ValidationError(_('An option cannot be compared with itself.'))
            if not rule.target_option_ids:
                raise ValidationError(_('Choose at least one option for the rule.'))

    def _text(self):
        self.ensure_one()
        if self.message:
            return self.message
        names = ', '.join(self.target_option_ids.mapped('name'))
        if self.rule_type == 'requires':
            return _('%(option)s requires one of: %(names)s.', option=self.option_id.name, names=names)
        return _('%(option)s is not compatible with: %(names)s.', option=self.option_id.name, names=names)


class CpqPriceRule(models.Model):
    _name = 'axcpq.price.rule'
    _description = 'CPQ Price Rule'
    _order = 'sequence, id'

    template_id = fields.Many2one('axcpq.template', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='template_id.currency_id')
    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    min_quantity = fields.Float('From Quantity', default=1.0, digits='Product Unit of Measure',
                                help='Applies from this number of configured products on the quotation.')
    option_ids = fields.Many2many('axcpq.option', 'axcpq_price_rule_option_rel', 'rule_id', 'option_id',
                                  string='When All Selected', domain="[('template_id', '=', template_id)]",
                                  help='Leave empty to apply to every configuration from the quantity.')
    discount_type = fields.Selection([
        ('percent', 'Percentage'),
        ('amount', 'Amount per unit'),
    ], default='percent', required=True)
    discount_value = fields.Float('Discount', required=True)

    @api.constrains('discount_value', 'discount_type', 'min_quantity')
    def _check_discount(self):
        for rule in self:
            if rule.discount_value <= 0 or rule.min_quantity < 0:
                raise ValidationError(_('%s: the discount must be above zero.', rule.name))
            if rule.discount_type == 'percent' and rule.discount_value > 100:
                raise ValidationError(_('%s: a percentage discount cannot be above 100.', rule.name))


class CpqOperation(models.Model):
    _name = 'axcpq.operation'
    _description = 'CPQ Operation'
    _order = 'sequence, id'

    template_id = fields.Many2one('axcpq.template', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True, translate=True)
    workcenter_id = fields.Many2one('mrp.workcenter', string='Work Center', required=True)
    duration = fields.Float('Duration (minutes)', default=60.0)
    option_id = fields.Many2one('axcpq.option', string='Only With Option', ondelete='cascade',
                                domain="[('template_id', '=', template_id)]",
                                help='Leave empty to always include the operation.')

    @api.constrains('duration')
    def _check_duration(self):
        for operation in self:
            if operation.duration < 0:
                raise ValidationError(_('The duration of an operation cannot be negative.'))
