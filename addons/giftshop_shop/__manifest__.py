{
    'name': 'Gift Shop Sales Extras',
    'version': '20.0.1.2.0',
    'category': 'Sales',
    'summary': 'Order discounts split by price, including POS, driver details, internal commission, and company seal.',
    'license': 'LGPL-3',
    'depends': [
        'sale_management',
        'sale_margin',
        'account',
        'stock',
        'point_of_sale',
    ],
    'data': [
        'views/sale_order_views.xml',
        'views/account_move_views.xml',
        'views/stock_picking_views.xml',
        'views/res_company_views.xml',
        'views/pos_order_views.xml',
        'report/sale_report_templates.xml',
        'report/invoice_report_templates.xml',
        'report/delivery_report_templates.xml',
        'report/pos_receipt_templates.xml',
    ],
    'assets': {
        'point_of_sale._assets_pos': [
            'giftshop_shop/static/src/**/*',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
