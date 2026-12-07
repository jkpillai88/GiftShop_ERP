{
    'name': 'Gift Shop Custom Orders',
    'version': '20.0.1.0.0',
    'category': 'Sales',
    'summary': 'Track customised gift orders for Gift World.',
    'license': 'LGPL-3',
    'depends': [
        'sale_management',
        'point_of_sale',
        'pos_sale',
    ],
    'data': [
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'views/custom_gift_order_views.xml',
    ],
    'installable': True,
    'application': True,
}
