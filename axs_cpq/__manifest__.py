{
    'name': 'AXSync CPQ: Configure, Price, Quote',
    'version': '17.0.1.0.0',
    'summary': 'Configure complex products with rules, price them live, quote in one click and manufacture with '
               'the right bill of materials',
    'description': 'Product configurator for sales: option groups, mandatory and optional components, quantities, '
                   'compatibility rules, live pricing with markup and discounts, live stock, one-click quotations, '
                   'manufacturing or kit bills of materials and manufacturing orders with operations.',
    'category': 'Sales/Sales',
    'author': 'AXSync',
    'website': 'https://axsync.com',
    'support': 'hunain@axsync.com',
    'license': 'OPL-1',
    'price': 120.0,
    'currency': 'USD',
    'depends': ['sale_management', 'sale_mrp'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/data.xml',
        'report/report.xml',
        'report/report_templates.xml',
        'views/template_views.xml',
        'views/configuration_views.xml',
        'views/sale_views.xml',
        'views/res_config_settings_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'axs_cpq/static/src/scss/cpq.scss',
            'axs_cpq/static/src/js/options_field.js',
            'axs_cpq/static/src/xml/options_field.xml',
        ],
    },
    'images': ['static/description/banner.png'],
    'installable': True,
    'application': False,
}
