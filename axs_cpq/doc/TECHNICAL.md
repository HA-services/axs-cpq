# AXSync CPQ: Technical Guide

Module `axs_cpq`, version 1.0.0, license OPL-1. Depends on `sale_management` and `sale_mrp`. No changes to Odoo core
files: model inheritance, view inheritance, new models and one backend field widget.

## Structure

| Path | Content |
|---|---|
| `models/tools.py` | Version helpers: storable and consumable product values, service check, prices from pricelists, currency conversion, grouped counts |
| `models/template.py` | `axcpq.template`, `axcpq.section`, `axcpq.option`, `axcpq.rule`, `axcpq.price.rule`, `axcpq.operation` |
| `models/configuration.py` | `axcpq.configuration`, `axcpq.configuration.line`, `axcpq.configuration.operation` |
| `models/sale.py` | `sale.order` (confirm, cancel, draft hooks, buttons), `sale.order.line` (price, quantity sync, reconfigure) |
| `models/mrp.py`, `models/product.py` | Links from manufacturing orders and products to their configuration |
| `models/res_company.py`, `models/res_config_settings.py` | Stock check policy, manufacturing order confirmation |
| `static/src/` | `axcpq_options` field widget (extends the standard X2Many field), template and styles |
| `report/` | Configuration Summary |
| `tests/test_cpq.py` | 21 server tests |

## Configuration engine

- `line_ids` is a stored computed one2many (editable) filled from the template when the template changes: one line
  per option, selected when mandatory or default, with the default quantity.
- `axcpq.configuration.line.unit_price` is stored: product price from the pricelist for `qty x configuration
  quantity` (`pricelist._get_product_price`) or the component sales price, fixed price converted, or zero.
- `_compute_prices` stores base price, option total, markup, discount (applicable `axcpq.price.rule`, capped at the
  gross price), unit price and total.
- `_check_configuration()` returns blocking messages, issues per line and per group and the stock flag. It checks
  required groups, choose one, minimum and maximum choices, mandatory options, quantity limits, rules and, with the
  block policy, shortages. `is_valid`, `issue_text` and `check_data` (JSON per option and group for the widget) are
  computed from it.
- `operation_ids` is a stored computed one2many rebuilt from the template operations that apply to the selection;
  edited lines of operations that still apply are kept.
- `bom_type` follows the template policy; `auto` gives `normal` when a selected option needs assembly or an
  operation applies.

## Quotation and manufacturing

- `action_add_to_order` checks access and validity, creates the quotation when needed, then `_sync_product` (one
  `product.template` per configuration, storable for manufacture, consumable for kits, values copied from the
  template product) and `_sync_bom` (lines without services, operations with manual time for manufacture), then
  creates or updates the quotation line. Product and bill of materials are written with `sudo` after the access
  check on the configuration.
- `sale.order.line._compute_price_unit` keeps the configuration price for configured lines; writing the quantity
  updates the configuration quantity and price.
- `sale.order.action_confirm` validates configured lines first, then `_on_order_confirmed` locks the configurations
  and creates `mrp.production` with the configuration bill of materials (confirmed when the company setting is on).
  `_action_cancel` cancels draft or confirmed productions; `action_draft` sets configurations back to quoted.
- Locked configurations refuse writes outside the module's own context (`axcpq_sync`).

## Widget

`axcpq_options` extends `X2ManyField` (registry entry with `useSubView`), renders the configuration lines as cards
grouped by group, and uses `record.update` for selection and quantity, so the standard onchange computes prices and
checks. Single choice groups select the clicked option first and then clear the others from the refreshed list.
Issues come from the parent field `check_data`.

## Security

- Group `group_axcpq_manager` (CPQ Manager), implied by `sales_team.group_sale_manager`.
- Templates and their parts: read for salespeople and manufacturing users, full for CPQ managers.
- Configurations, lines and operations: full for salespeople with rules on own documents (`user_id`), all for
  `group_sale_salesman_all_leads`, read for manufacturing users; company rules on templates and configurations.
- Each record rule has one group so that the Odoo 20 access conversion maps them one to one.

## Version differences handled in the branches

| Topic | Handling |
|---|---|
| Storable products | 16 and 17 `type = 'product'`; 18+ `is_storable` |
| Views | 16 and 17 `tree`, kanban `kanban-box`, chatter markup; 16 `attrs` and settings overlay |
| Widget | 16 registers the component class; 17+ the field descriptor; 20 templates use `this.` |
| Display names | 16 `name_get`; 17+ `_compute_display_name` |
| Bill of materials units | left to the product units (field renamed on 20) |
| Constraints | 19+ `models.Constraint` |
| Access | 20 `ir.access.csv` generated from the access list and rules |
| Icons | 20 Material icon names |

## Tests

    odoo-bin -d <db> -u axs_cpq --test-tags axs_cpq --stop-after-init

21 tests: defaults and live pricing, the form onchange, group and quantity validation, compatibility rules, price
rules, pricelist prices, operations that follow the selection, the automatic bill of materials type, stock policy,
template constraints and copy, quotation with product, bill of materials, manufacturing order and work orders, kit
deliveries, configuring from a quotation and reconfiguring with quantity sync, cancel, draft and line removal,
settings, refused confirmation, the summary report, access for salespeople, managers and manufacturing users,
company rules and a 200 option template.
