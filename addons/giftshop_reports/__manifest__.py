{
    'name': 'Gift Shop Product Lookup and Profit',
    'version': '20.0.1.1.0',
    'category': 'Sales',
    'summary': 'Barcode product information screen, including POS, and product-wise profit report.',
    'license': 'LGPL-3',
    'depends': [
        'barcodes',
        'stock',
        'sale_margin',
        'point_of_sale',
        'pos_sale_margin',
        'giftshop_shop',
    ],
    'data': [
        'security/ir.access.csv',
        'views/product_lookup_views.xml',
        'views/profit_report_views.xml',
        'report/profit_report_templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'giftshop_reports/static/src/js/scan_barcode_field.js',
            'giftshop_reports/static/src/xml/scan_barcode_field.xml',
        ],
        'point_of_sale._assets_pos': [
            'giftshop_reports/static/src/js/pos_scan.js',
            'giftshop_reports/static/src/js/pos_control_buttons.js',
            'giftshop_reports/static/src/xml/pos_scan.xml',
        ],
    },
    'installable': True,
    'application': False,
}
