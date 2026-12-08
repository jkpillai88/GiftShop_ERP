{
    'name': 'Gift Shop Financial Statements',
    'version': '20.0.1.0.0',
    'category': 'Accounting',
    'summary': 'Trial balance, general ledger, profit and loss, and balance sheet for Community.',
    'license': 'LGPL-3',
    'depends': [
        'account',
    ],
    'data': [
        'security/ir.access.csv',
        'wizard/financial_report_views.xml',
        'report/financial_report_templates.xml',
    ],
    'installable': True,
    'application': False,
}
