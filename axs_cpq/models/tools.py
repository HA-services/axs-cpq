"""Small helpers that hide differences between Odoo versions."""
from odoo import fields
from odoo.tools import format_amount


def storable_values(env):
    """Values that make a product storable (Odoo 18+ uses a flag, older versions a type)."""
    if 'is_storable' in env['product.template']._fields:
        return {'type': 'consu', 'is_storable': True}
    return {'type': 'product'}


def consumable_values(env):
    if 'is_storable' in env['product.template']._fields:
        return {'type': 'consu', 'is_storable': False}
    return {'type': 'consu'}


def is_storable(product):
    if 'is_storable' in product._fields:
        return product.type == 'consu' and product.is_storable
    return product.type == 'product'


def is_service(product):
    return product.type == 'service'


def sale_uom_field(env):
    return 'product_uom_id' if 'product_uom_id' in env['sale.order.line']._fields else 'product_uom'


def money(env, amount, currency):
    return format_amount(env, amount or 0.0, currency) if currency else '%.2f' % (amount or 0.0)


def product_price(product, quantity, pricelist, currency, company):
    """Unit price of a component, from the pricelist when there is one, in ``currency``."""
    if pricelist:
        price = pricelist._get_product_price(product, quantity or 1.0)
        source = pricelist.currency_id
    else:
        price = product.lst_price
        source = product.currency_id or company.currency_id
    if source and currency and source != currency:
        price = source._convert(price, currency, company, fields.Date.context_today(product))
    return price


def convert(amount, source, currency, company, record):
    if source and currency and source != currency:
        return source._convert(amount, currency, company, fields.Date.context_today(record))
    return amount


def count_by(model, domain, field):
    """``{id: count}`` of ``model`` records matching ``domain`` grouped by the many2one ``field``."""
    import inspect
    if 'aggregates' in inspect.signature(type(model)._read_group).parameters:
        return {record.id: count for record, count in model._read_group(domain, [field], ['__count'])}
    return {row[field][0]: row['%s_count' % field] for row in model.read_group(domain, [field], [field]) if row[field]}
