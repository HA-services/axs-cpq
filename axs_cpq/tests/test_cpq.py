import time

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase

from odoo.addons.axs_cpq.models import tools


@tagged('post_install', '-at_install', 'axs_cpq')
class CpqCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.company = env.company
        cls.stock_location = env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1).lot_stock_id
        storable = tools.storable_values(env)

        def product(name, price, qty=None, **extra):
            values = dict(storable, name=name, list_price=price, **extra)
            record = env['product.product'].create(values)
            if qty:
                env['stock.quant'].with_context(inventory_mode=True).create({
                    'product_id': record.id, 'location_id': cls.stock_location.id, 'inventory_quantity': qty,
                }).action_apply_inventory()
            return record

        cls.product = product
        cls.case = product('Tower Case', 80.0, 50)
        cls.cpu_i5 = product('CPU i5', 200.0, 20)
        cls.cpu_i7 = product('CPU i7', 320.0, 2)
        cls.ram_16 = product('RAM 16 GB', 60.0, 100)
        cls.cooler = product('Water Cooler', 90.0, 10)
        cls.wifi = product('Wi-Fi Card', 25.0, 30)
        cls.warranty = env['product.product'].create({'name': 'Extended Warranty', 'type': 'service', 'list_price': 49.0})
        cls.finished = env['product.template'].create(dict(storable, name='Custom PC', list_price=0.0))
        cls.workcenter = env['mrp.workcenter'].create({'name': 'Assembly Bench'})
        cls.partner = env['res.partner'].create({'name': 'Northwind Studio'})

        cls.template = env['axcpq.template'].create({
            'name': 'Custom PC',
            'product_tmpl_id': cls.finished.id,
            'base_price': 100.0,
            'markup_percent': 10.0,
            'bom_policy': 'normal',
        })
        sections = env['axcpq.section'].create([
            {'template_id': cls.template.id, 'name': 'Chassis', 'sequence': 1, 'selection': 'single', 'required': True},
            {'template_id': cls.template.id, 'name': 'Processor', 'sequence': 2, 'selection': 'single', 'required': True},
            {'template_id': cls.template.id, 'name': 'Memory', 'sequence': 3, 'selection': 'single'},
            {'template_id': cls.template.id, 'name': 'Extras', 'sequence': 4, 'selection': 'multiple', 'max_select': 2},
        ])
        cls.s_case, cls.s_cpu, cls.s_ram, cls.s_extra = sections
        Option = env['axcpq.option']
        cls.o_case = Option.create({'section_id': cls.s_case.id, 'product_id': cls.case.id, 'mandatory': True})
        cls.o_i5 = Option.create({'section_id': cls.s_cpu.id, 'product_id': cls.cpu_i5.id, 'is_default': True,
                                  'sequence': 1})
        cls.o_i7 = Option.create({'section_id': cls.s_cpu.id, 'product_id': cls.cpu_i7.id, 'sequence': 2,
                                  'needs_assembly': True})
        cls.o_ram = Option.create({'section_id': cls.s_ram.id, 'product_id': cls.ram_16.id, 'is_default': True,
                                   'qty_default': 2, 'qty_min': 1, 'qty_max': 4, 'qty_editable': True})
        cls.o_cooler = Option.create({'section_id': cls.s_extra.id, 'product_id': cls.cooler.id,
                                      'price_mode': 'fixed', 'fixed_price': 75.0})
        cls.o_wifi = Option.create({'section_id': cls.s_extra.id, 'product_id': cls.wifi.id, 'price_mode': 'free'})
        cls.o_warranty = Option.create({'section_id': cls.s_extra.id, 'product_id': cls.warranty.id})
        env['axcpq.rule'].create([
            {'template_id': cls.template.id, 'option_id': cls.o_i7.id, 'rule_type': 'requires',
             'target_option_ids': [Command.set(cls.o_cooler.ids)]},
            {'template_id': cls.template.id, 'option_id': cls.o_i5.id, 'rule_type': 'excludes',
             'target_option_ids': [Command.set(cls.o_cooler.ids)], 'message': 'The i5 case has no room for water cooling.'},
        ])
        env['axcpq.operation'].create([
            {'template_id': cls.template.id, 'name': 'Assemble', 'workcenter_id': cls.workcenter.id, 'duration': 45,
             'sequence': 1},
            {'template_id': cls.template.id, 'name': 'Fit water cooling', 'workcenter_id': cls.workcenter.id,
             'duration': 20, 'sequence': 2, 'option_id': cls.o_cooler.id},
        ])

    def configure(self, **values):
        values.setdefault('template_id', self.template.id)
        values.setdefault('partner_id', self.partner.id)
        return self.env['axcpq.configuration'].create(values)

    def line(self, config, option):
        return config.line_ids.filtered(lambda l: l.option_id == option)

    def select(self, config, *options, unselect=()):
        commands = []
        for option in options:
            commands.append(Command.update(self.line(config, option).id, {'selected': True}))
        for option in unselect:
            commands.append(Command.update(self.line(config, option).id, {'selected': False}))
        config.write({'line_ids': commands})


class TestConfigurator(CpqCase):

    def test_defaults_and_live_pricing(self):
        config = self.configure()
        self.assertTrue(config.name.startswith('CPQ/'))
        self.assertEqual(len(config.line_ids), 7)
        selected = config.line_ids.filtered('selected').mapped('option_id')
        self.assertEqual(selected, self.o_case | self.o_i5 | self.o_ram)
        self.assertEqual(self.line(config, self.o_ram).qty, 2)
        # 80 case + 200 i5 + 2 x 60 RAM = 400; markup 10 % = 40; base 100
        self.assertAlmostEqual(config.component_total, 400.0)
        self.assertAlmostEqual(config.markup_amount, 40.0)
        self.assertAlmostEqual(config.price_unit, 540.0)
        self.assertTrue(config.is_valid, config.issue_text)
        self.select(config, self.o_i7, self.o_cooler, unselect=[self.o_i5])
        # 80 + 320 + 120 + 75 fixed = 595, markup 59.5, base 100
        self.assertAlmostEqual(config.price_unit, 754.5)
        self.select(config, self.o_wifi)
        self.assertAlmostEqual(config.price_unit, 754.5, msg='Included options cost nothing')
        self.assertEqual(self.line(config, self.o_wifi).price_label, 'Included')
        config.quantity = 3
        self.assertAlmostEqual(config.amount_total, 754.5 * 3)
        self.assertIn('Processor: CPU i7', config.summary)
        self.assertIn('Memory: RAM 16 GB x 2', config.summary)

    def test_form_onchange(self):
        """The configurator form fills the options when the product is chosen and prices them live."""
        form = Form(self.env['axcpq.configuration'])
        form.template_id = self.template
        form.partner_id = self.partner
        self.assertEqual(len(form.line_ids), 7)
        self.assertAlmostEqual(form.price_unit, 540.0)
        with form.line_ids.edit(5) as line:
            line.selected = True
        self.assertAlmostEqual(form.price_unit, 540.0)
        config = form.save()
        self.assertTrue(self.line(config, self.o_wifi).selected)

    def test_group_and_quantity_validation(self):
        config = self.configure()
        self.select(config, self.o_i7)
        result = config._check_configuration()
        self.assertIn('Processor: Choose only one option.', result['messages'])
        self.assertFalse(config.is_valid)
        self.select(config, unselect=[self.o_i5, self.o_i7])
        self.assertIn('Processor: Choose an option.', config.issue_text)
        self.select(config, self.o_i5, unselect=[self.o_case])
        self.assertIn('Tower Case is always included.', config.issue_text)
        self.select(config, self.o_case)
        config.write({'line_ids': [Command.update(self.line(config, self.o_ram).id, {'qty': 6})]})
        self.assertIn('RAM 16 GB: Quantity from 1 to 4.', config.issue_text)
        self.assertEqual(self.line(config, self.o_ram).issue, 'Quantity from 1 to 4.')
        config.write({'line_ids': [Command.update(self.line(config, self.o_ram).id, {'qty': 4})]})
        self.select(config, self.o_wifi, self.o_warranty)
        self.assertTrue(config.is_valid, config.issue_text)
        self.s_extra.max_select = 1
        config.invalidate_recordset()
        self.assertIn('Extras: Choose only one option.', config.issue_text)
        self.assertEqual(self.line(config, self.o_wifi).section_issue, 'Choose only one option.')
        with self.assertRaises(UserError):
            config.action_add_to_order()

    def test_compatibility_rules(self):
        config = self.configure()
        self.select(config, self.o_cooler)
        self.assertIn('The i5 case has no room for water cooling.', config.issue_text)
        self.assertEqual(self.line(config, self.o_cooler).issue, 'Not compatible with CPU i5.')
        self.select(config, self.o_i7, unselect=[self.o_i5, self.o_cooler])
        self.assertIn('CPU i7 requires one of: Water Cooler.', config.issue_text)
        self.assertEqual(self.line(config, self.o_i7).issue, 'CPU i7 requires one of: Water Cooler.')
        self.select(config, self.o_cooler)
        self.assertTrue(config.is_valid, config.issue_text)
        with self.assertRaises(ValidationError):
            self.env['axcpq.rule'].create({'template_id': self.template.id, 'option_id': self.o_i5.id,
                                           'target_option_ids': [Command.set(self.o_i5.ids)]})

    def test_price_rules(self):
        self.env['axcpq.price.rule'].create([
            {'template_id': self.template.id, 'name': 'Volume 5+', 'min_quantity': 5, 'discount_type': 'percent',
             'discount_value': 10},
            {'template_id': self.template.id, 'name': 'Wireless bundle', 'option_ids': [Command.set(self.o_wifi.ids)],
             'discount_type': 'amount', 'discount_value': 15},
        ])
        config = self.configure()
        self.assertFalse(config.discount_amount)
        config.quantity = 5
        self.assertAlmostEqual(config.discount_amount, 54.0)
        self.assertEqual(config.discount_names, 'Volume 5+')
        self.select(config, self.o_wifi)
        self.assertAlmostEqual(config.discount_amount, 69.0)
        self.assertEqual(config.discount_names, 'Volume 5+, Wireless bundle')
        self.assertAlmostEqual(config.price_unit, 540.0 - 69.0)
        self.assertAlmostEqual(config.amount_total, (540.0 - 69.0) * 5)
        with self.assertRaises(ValidationError):
            self.env['axcpq.price.rule'].create({'template_id': self.template.id, 'name': 'Bad',
                                                 'discount_type': 'percent', 'discount_value': 120})

    def test_pricelist_prices(self):
        pricelist = self.env['product.pricelist'].create({
            'name': 'Partner prices', 'currency_id': self.company.currency_id.id,
            'item_ids': [Command.create({'applied_on': '0_product_variant', 'product_id': self.cpu_i5.id,
                                         'compute_price': 'fixed', 'fixed_price': 150.0})],
        })
        config = self.configure(pricelist_id=pricelist.id)
        self.assertAlmostEqual(self.line(config, self.o_i5).unit_price, 150.0)
        self.assertAlmostEqual(config.component_total, 350.0)

    def test_operations_follow_selection(self):
        config = self.configure()
        self.assertEqual(config.operation_ids.mapped('name'), ['Assemble'])
        config.operation_ids.duration = 50
        self.select(config, self.o_i7, self.o_cooler, unselect=[self.o_i5])
        self.assertEqual(config.operation_ids.mapped('name'), ['Assemble', 'Fit water cooling'])
        self.assertEqual(config.operation_ids[0].duration, 50, 'Edited operations are kept')
        self.select(config, self.o_i5, unselect=[self.o_i7, self.o_cooler])
        self.assertEqual(config.operation_ids.mapped('name'), ['Assemble'])

    def test_bom_policy_auto(self):
        self.template.bom_policy = 'auto'
        self.template.operation_ids.unlink()
        config = self.configure()
        self.assertEqual(config.bom_type, 'phantom')
        self.select(config, self.o_i7, self.o_cooler, unselect=[self.o_i5])
        self.assertEqual(config.bom_type, 'normal', 'An option that needs assembly makes a manufactured product')

    def test_stock_policy(self):
        config = self.configure(quantity=3)
        self.select(config, self.o_i7, self.o_cooler, unselect=[self.o_i5])
        line = self.line(config, self.o_i7)
        self.assertEqual(line.stock_state, 'short')
        self.assertEqual(line.stock_label, '2 in stock')
        self.assertEqual(self.line(config, self.o_warranty).stock_state, 'none')
        self.assertTrue(config.stock_short)
        self.assertTrue(config.is_valid, 'Shortages only warn by default')
        self.company.axcpq_stock_policy = 'block'
        config.invalidate_recordset()
        self.assertIn('Not enough stock for: CPU i7.', config.issue_text)
        self.company.axcpq_stock_policy = 'none'
        config.invalidate_recordset()
        self.assertFalse(config.stock_short)

    def test_template_rules_and_copy(self):
        with self.assertRaises(ValidationError):
            self.env['axcpq.option'].create({'section_id': self.s_ram.id, 'product_id': self.ram_16.id,
                                             'qty_min': 3, 'qty_max': 2, 'qty_default': 2})
        with self.assertRaises(ValidationError):
            self.env['axcpq.section'].create({'template_id': self.template.id, 'name': 'Bad', 'selection': 'single',
                                              'min_select': 2})
        copy = self.template.copy()
        self.assertEqual(copy.name, 'Custom PC (copy)')
        self.assertEqual(len(copy.option_ids), 7)
        rule = copy.rule_ids.filtered(lambda r: r.rule_type == 'requires')
        self.assertEqual(rule.option_id.template_id, copy)
        self.assertEqual(rule.target_option_ids.template_id, copy)
        self.assertEqual(copy.operation_ids.filtered('option_id').option_id.template_id, copy)
        self.assertEqual(self.template.configuration_count, 0)
        self.configure()
        self.template.invalidate_recordset()
        self.assertEqual(self.template.configuration_count, 1)


class TestQuotationFlow(CpqCase):

    def test_quotation_bom_and_manufacturing_order(self):
        config = self.configure()
        self.select(config, self.o_i7, self.o_cooler, self.o_warranty, unselect=[self.o_i5])
        action = config.action_add_to_order()
        order = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual(order.partner_id, self.partner)
        self.assertEqual(config.state, 'quoted')
        line = config.sale_line_id
        self.assertEqual(line.order_id, order)
        self.assertAlmostEqual(line.price_unit, config.price_unit)
        self.assertIn(config.name, line.name)
        self.assertIn('Processor: CPU i7', line.name)
        product = config.product_id
        self.assertEqual(line.product_id, product)
        self.assertEqual(product.default_code, config.name)
        self.assertTrue(tools.is_storable(product))
        self.assertEqual(product.axcpq_configuration_id, config)
        bom = config.bom_id
        self.assertEqual(bom.type, 'normal')
        self.assertEqual(bom.product_id, product)
        self.assertEqual(set(bom.bom_line_ids.mapped('product_id.name')),
                         {'Tower Case', 'CPU i7', 'RAM 16 GB', 'Water Cooler'}, 'Services are not components')
        self.assertEqual(bom.operation_ids.mapped('name'), ['Assemble', 'Fit water cooling'])
        self.assertEqual(bom.operation_ids[0].time_cycle_manual, 45)
        order.action_confirm()
        self.assertEqual(config.state, 'confirmed')
        production = config.production_ids
        self.assertEqual(len(production), 1)
        self.assertEqual(production.bom_id, bom)
        self.assertEqual(production.origin, order.name)
        self.assertEqual(production.state, 'confirmed')
        self.assertEqual(len(production.move_raw_ids), 4)
        self.assertEqual(production.workorder_ids.mapped('name'), ['Assemble', 'Fit water cooling'])
        self.assertEqual(order.axcpq_production_count, 1)
        with self.assertRaises(UserError):
            config.quantity = 4
        with self.assertRaises(UserError):
            config.unlink()
        copy = config.copy()
        self.assertEqual(copy.state, 'draft')
        self.assertFalse(copy.sale_order_id or copy.product_id or copy.bom_id)
        self.assertNotEqual(copy.name, config.name)
        self.assertEqual(copy.line_ids.filtered('selected').mapped('option_id'),
                         config.line_ids.filtered('selected').mapped('option_id'))

    def test_kit_and_no_manufacturing(self):
        self.template.bom_policy = 'phantom'
        config = self.configure(quantity=2)
        config.action_add_to_order()
        self.assertEqual(config.bom_id.type, 'phantom')
        self.assertFalse(tools.is_storable(config.product_id))
        self.assertFalse(config.bom_id.operation_ids)
        order = config.sale_order_id
        order.action_confirm()
        self.assertFalse(config.production_ids)
        moves = order.picking_ids.move_ids
        self.assertEqual(set(moves.mapped('product_id.name')), {'Tower Case', 'CPU i5', 'RAM 16 GB'})
        self.assertEqual(moves.filtered(lambda m: m.product_id == self.ram_16).product_uom_qty, 4)

    def test_configure_from_quotation_and_reconfigure(self):
        order = self.env['sale.order'].create({'partner_id': self.partner.id})
        action = order.action_axcpq_configure()
        config = self.env['axcpq.configuration'].with_context(action['context']).create(
            {'template_id': self.template.id})
        self.assertEqual(config.sale_order_id, order)
        self.assertEqual(config.partner_id, self.partner)
        config.action_add_to_order()
        line = config.sale_line_id
        self.assertEqual(order.order_line, line)
        self.assertEqual(line.action_axcpq_reconfigure()['res_id'], config.id)
        self.select(config, self.o_wifi)
        config.write({'line_ids': [Command.update(self.line(config, self.o_ram).id, {'qty': 4})]})
        config.action_add_to_order()
        self.assertEqual(order.order_line, line, 'Updating keeps the same line')
        self.assertAlmostEqual(line.price_unit, config.price_unit)
        self.assertEqual(set(config.bom_id.bom_line_ids.mapped('product_id.name')),
                         {'Tower Case', 'CPU i5', 'RAM 16 GB', 'Wi-Fi Card'})
        self.assertEqual(config.bom_id.bom_line_ids.filtered(lambda l: l.product_id == self.ram_16).product_qty, 4)
        self.env['axcpq.price.rule'].create({'template_id': self.template.id, 'name': 'Volume 5+',
                                             'min_quantity': 5, 'discount_type': 'percent', 'discount_value': 10})
        line.product_uom_qty = 5
        self.assertEqual(config.quantity, 5)
        self.assertTrue(config.discount_amount)
        self.assertAlmostEqual(line.price_unit, config.price_unit)
        self.assertEqual(order.axcpq_configuration_count, 1)
        with self.assertRaises(UserError):
            config.write({'template_id': self.template.copy().id})

    def test_cancel_draft_and_line_removal(self):
        config = self.configure()
        config.action_add_to_order()
        order = config.sale_order_id
        order.action_confirm()
        production = config.production_ids
        self.assertEqual(production.state, 'confirmed')
        order._action_cancel()
        self.assertEqual(production.state, 'cancel')
        self.assertEqual(config.state, 'cancelled')
        order.action_draft()
        self.assertEqual(config.state, 'quoted')
        config.sale_line_id.unlink()
        self.assertEqual(config.state, 'draft')
        self.assertFalse(config.sale_order_id)
        config.unlink()
        self.assertFalse(config.exists())

    def test_settings_and_unconfirmed_mo(self):
        self.company.axcpq_confirm_mo = False
        config = self.configure()
        config.action_add_to_order()
        config.sale_order_id.action_confirm()
        self.assertEqual(config.production_ids.state, 'draft')
        self.template.auto_create_mo = False
        other = self.configure()
        other.action_add_to_order()
        other.sale_order_id.action_confirm()
        self.assertFalse(other.production_ids)
        settings = self.env['res.config.settings'].create({'axcpq_stock_policy': 'block'})
        settings.execute()
        self.assertEqual(self.company.axcpq_stock_policy, 'block')

    def test_confirm_refused_when_invalid(self):
        config = self.configure()
        config.action_add_to_order()
        self.select(config, self.o_cooler)
        with self.assertRaises(UserError):
            config.sale_order_id.action_confirm()
        with self.assertRaises(UserError):
            self.configure(partner_id=False).action_add_to_order()

    def test_summary_report(self):
        config = self.configure()
        html = self.env['ir.actions.report']._render_qweb_html('axs_cpq.action_report_configuration', config.ids)[0]
        html = html.decode()
        self.assertIn('Custom PC', html)
        self.assertIn('CPU i5', html)
        self.assertIn(config.name, html)
        self.assertEqual(config.action_print_summary()['report_name'], 'axs_cpq.report_configuration')


class TestAccess(CpqCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        group_field = 'group_ids' if 'group_ids' in Users._fields else 'groups_id'

        def user(login, *groups):
            return Users.create({'name': login.title(), 'login': login, 'email': '%s@example.com' % login,
                                 group_field: [Command.set([cls.env.ref(g).id for g in groups])]})

        cls.sales_a = user('sales_a', 'sales_team.group_sale_salesman')
        cls.sales_b = user('sales_b', 'sales_team.group_sale_salesman')
        cls.sales_manager = user('sales_boss', 'sales_team.group_sale_manager')
        cls.mrp_user = user('mrp_user', 'mrp.group_mrp_user')

    def test_salesperson_flow_and_visibility(self):
        Config = self.env['axcpq.configuration'].with_user(self.sales_a)
        config = Config.create({'template_id': self.template.id, 'partner_id': self.partner.id})
        config.action_add_to_order()
        self.assertTrue(config.product_id and config.bom_id)
        config.sale_order_id.with_user(self.sales_a).action_confirm()
        self.assertEqual(config.sudo().production_ids.state, 'confirmed')
        other = self.env['axcpq.configuration'].with_user(self.sales_b)
        self.assertFalse(other.search([('id', '=', config.id)]))
        with self.assertRaises(AccessError):
            config.with_user(self.sales_b).read(['name'])
        self.assertTrue(self.env['axcpq.configuration'].with_user(self.sales_manager).search([('id', '=', config.id)]))
        self.assertEqual(config.with_user(self.mrp_user).read(['name'])[0]['name'], config.name)
        with self.assertRaises(AccessError):
            config.with_user(self.mrp_user).write({'note': 'x'})

    def test_template_rights(self):
        template = self.template.with_user(self.sales_a)
        self.assertEqual(template.name, 'Custom PC')
        with self.assertRaises(AccessError):
            template.write({'base_price': 1.0})
        with self.assertRaises(AccessError):
            self.env['axcpq.option'].with_user(self.sales_a).create({'section_id': self.s_ram.id,
                                                                      'product_id': self.ram_16.id})
        self.template.with_user(self.sales_manager).write({'base_price': 120.0})
        self.assertEqual(self.template.base_price, 120.0)
        self.assertTrue(self.sales_manager.has_group('axs_cpq.group_axcpq_manager'))

    def test_company_rule(self):
        other_company = self.env['res.company'].create({'name': 'Other Company'})
        template = self.env['axcpq.template'].create({'name': 'Elsewhere', 'company_id': other_company.id,
                                                      'product_tmpl_id': self.finished.id})
        visible = self.env['axcpq.template'].with_user(self.sales_a).search([('id', '=', template.id)])
        self.assertFalse(visible)


class TestScale(CpqCase):

    def test_large_template(self):
        template = self.env['axcpq.template'].create({'name': 'Large', 'product_tmpl_id': self.finished.id})
        products = self.env['product.product'].create([
            dict(tools.consumable_values(self.env), name='Part %03d' % i, list_price=i + 1) for i in range(200)])
        for group in range(10):
            section = self.env['axcpq.section'].create({'template_id': template.id, 'name': 'Group %s' % group,
                                                        'selection': 'multiple', 'sequence': group})
            self.env['axcpq.option'].create([
                {'section_id': section.id, 'product_id': products[group * 20 + i].id, 'is_default': i < 3}
                for i in range(20)])
        start = time.time()
        config = self.configure(template_id=template.id)
        self.assertEqual(len(config.line_ids), 200)
        self.assertEqual(len(config.line_ids.filtered('selected')), 30)
        self.assertTrue(config.is_valid)
        config.write({'line_ids': [Command.update(l.id, {'selected': True}) for l in config.line_ids[:50]]})
        self.assertEqual(len(config.line_ids.filtered('selected')), 71)
        config.action_add_to_order()
        self.assertEqual(len(config.bom_id.bom_line_ids), 71)
        self.assertLess(time.time() - start, 30)
