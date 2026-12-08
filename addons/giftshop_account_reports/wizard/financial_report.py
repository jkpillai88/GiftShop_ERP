from odoo import Command, api, fields, models
from odoo.exceptions import UserError


ASSET_TYPES = {
    'asset_receivable',
    'asset_cash',
    'asset_current',
    'asset_non_current',
    'asset_prepayments',
    'asset_fixed',
}
LIABILITY_TYPES = {
    'liability_payable',
    'liability_credit_card',
    'liability_current',
    'liability_non_current',
}
EQUITY_TYPES = {
    'equity',
    'equity_unaffected',
    'equity_retained',
}
INCOME_TYPES = {
    'income',
    'income_other',
}
EXPENSE_TYPES = {
    'expense',
    'expense_other',
    'expense_depreciation',
    'expense_direct_cost',
}
PNL_TYPES = INCOME_TYPES | EXPENSE_TYPES


class GiftshopAccountReportWizard(models.TransientModel):
    _name = 'giftshop.account.report.wizard'
    _description = 'Financial Statement'
    _check_company_auto = True

    report_type = fields.Selection(
        selection=[
            ('trial_balance', 'Trial Balance'),
            ('general_ledger', 'General Ledger'),
            ('profit_loss', 'Profit and Loss'),
            ('balance_sheet', 'Balance Sheet'),
        ],
        string='Report',
        required=True,
        default='trial_balance',
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )
    date_from = fields.Date(
        string='Start Date',
        default=lambda self: fields.Date.context_today(self).replace(day=1),
    )
    date_to = fields.Date(
        string='End Date',
        required=True,
        default=fields.Date.context_today,
    )
    account_id = fields.Many2one(
        comodel_name='account.account',
        string='Account',
    )
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        related='company_id.currency_id',
    )
    line_ids = fields.One2many(
        comodel_name='giftshop.account.report.line',
        inverse_name='wizard_id',
        string='Lines',
    )

    def _report_title(self):
        self.ensure_one()
        titles = {
            'trial_balance': self.env._('Trial Balance'),
            'general_ledger': self.env._('General Ledger'),
            'profit_loss': self.env._('Profit and Loss'),
            'balance_sheet': self.env._('Balance Sheet'),
        }
        return titles[self.report_type]

    def _check_wizard(self):
        for wizard in self:
            if wizard.report_type != 'balance_sheet' and not wizard.date_from:
                raise UserError(self.env._('Enter a start date.'))
            if wizard.date_from and wizard.date_from > wizard.date_to:
                raise UserError(self.env._('The start date must be on or before the end date.'))
            if wizard.report_type == 'general_ledger' and not wizard.account_id:
                raise UserError(self.env._('Select an account for the general ledger.'))

    def _posted_domain(self, date_from=None, date_to=None, account=None):
        self.ensure_one()
        domain = [
            ('parent_state', '=', 'posted'),
            ('company_id', '=', self.company_id.id),
            ('display_type', 'not in', ('line_section', 'line_subsection', 'line_note')),
        ]
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))
        if account:
            domain.append(('account_id', '=', account.id))
        return domain

    def _aggregate(self, date_from=None, date_to=None, account=None):
        self.ensure_one()
        grouped = {}
        lines = self.env['account.move.line'].search(
            self._posted_domain(date_from=date_from, date_to=date_to, account=account)
        )
        for line in lines:
            bucket = grouped.setdefault(line.account_id.id, {
                'account': line.account_id,
                'debit': 0.0,
                'credit': 0.0,
                'balance': 0.0,
            })
            bucket['debit'] += line.debit
            bucket['credit'] += line.credit
            bucket['balance'] += line.balance
        currency = self.company_id.currency_id
        for bucket in grouped.values():
            bucket['debit'] = currency.round(bucket['debit'])
            bucket['credit'] = currency.round(bucket['credit'])
            bucket['balance'] = currency.round(bucket['balance'])
        return grouped

    def _active_buckets(self, grouped):
        currency = self.company_id.currency_id
        buckets = [
            bucket for bucket in grouped.values()
            if not currency.is_zero(bucket['debit']) or not currency.is_zero(bucket['credit'])
        ]

        def sort_key(bucket):
            code = bucket['account'].with_company(self.company_id).code or ''
            return (code, bucket['account'].id)

        return sorted(buckets, key=sort_key)

    def _account_name(self, account):
        account = account.with_company(self.company_id)
        name = account.name or ''
        if isinstance(name, dict):
            name = name.get(self.env.lang) or name.get('en_US') or ''
        code = account.code or ''
        return f'{code} {name}'.strip()

    def _account_line(self, bucket, balance):
        return {
            'kind': 'account',
            'account_id': bucket['account'].id,
            'name': self._account_name(bucket['account']),
            'debit': bucket['debit'],
            'credit': bucket['credit'],
            'balance': balance,
        }

    def _section(self, name, debit=0.0, credit=0.0, balance=0.0):
        return {
            'kind': 'section',
            'name': name,
            'debit': debit,
            'credit': credit,
            'balance': balance,
        }

    def _total(self, name, debit=0.0, credit=0.0, balance=0.0):
        return {
            'kind': 'total',
            'name': name,
            'debit': debit,
            'credit': credit,
            'balance': balance,
        }

    def _sum(self, buckets, field):
        currency = self.company_id.currency_id
        return currency.round(sum(bucket[field] for bucket in buckets))

    def _trial_balance_lines(self):
        buckets = self._active_buckets(self._aggregate(self.date_from, self.date_to))
        lines = [self._account_line(bucket, bucket['balance']) for bucket in buckets]
        lines.append(self._total(
            self.env._('Total'),
            debit=self._sum(buckets, 'debit'),
            credit=self._sum(buckets, 'credit'),
            balance=self._sum(buckets, 'balance'),
        ))
        return lines

    def _general_ledger_lines(self):
        currency = self.company_id.currency_id
        account = self.account_id
        opening_buckets = self._aggregate(date_to=fields.Date.add(self.date_from, days=-1), account=account)
        opening = opening_buckets.get(account.id, {'debit': 0.0, 'credit': 0.0, 'balance': 0.0})
        lines = [{
            'kind': 'section',
            'name': self.env._('Opening balance'),
            'debit': opening['debit'],
            'credit': opening['credit'],
            'balance': opening['balance'],
        }]
        running = opening['balance']
        period = self.env['account.move.line'].search(
            self._posted_domain(self.date_from, self.date_to, account),
            order='date, id',
        )
        period_debit = 0.0
        period_credit = 0.0
        for move_line in period:
            running = currency.round(running + move_line.balance)
            period_debit = currency.round(period_debit + move_line.debit)
            period_credit = currency.round(period_credit + move_line.credit)
            lines.append({
                'kind': 'move',
                'account_id': account.id,
                'date': move_line.date,
                'move_name': move_line.move_id.name or '',
                'partner_name': move_line.partner_id.display_name or '',
                'name': move_line.name or move_line.move_id.ref or '',
                'debit': move_line.debit,
                'credit': move_line.credit,
                'balance': running,
            })
        lines.append(self._total(
            self.env._('Closing balance'),
            debit=period_debit,
            credit=period_credit,
            balance=running,
        ))
        return lines

    def _profit_loss_lines(self):
        buckets = self._active_buckets(self._aggregate(self.date_from, self.date_to))
        income = [bucket for bucket in buckets if bucket['account'].account_type in INCOME_TYPES]
        expense = [bucket for bucket in buckets if bucket['account'].account_type in EXPENSE_TYPES]
        income_amount = self.company_id.currency_id.round(
            sum(-(bucket['balance']) for bucket in income)
        )
        expense_amount = self._sum(expense, 'balance')
        lines = [self._section(self.env._('Income'))]
        lines.extend(self._account_line(bucket, -bucket['balance']) for bucket in income)
        lines.append(self._total(
            self.env._('Total income'),
            debit=self._sum(income, 'debit'),
            credit=self._sum(income, 'credit'),
            balance=income_amount,
        ))
        lines.append(self._section(self.env._('Expenses')))
        lines.extend(self._account_line(bucket, bucket['balance']) for bucket in expense)
        lines.append(self._total(
            self.env._('Total expenses'),
            debit=self._sum(expense, 'debit'),
            credit=self._sum(expense, 'credit'),
            balance=expense_amount,
        ))
        lines.append(self._total(
            self.env._('Net profit'),
            balance=self.company_id.currency_id.round(income_amount - expense_amount),
        ))
        return lines

    def _balance_sheet_lines(self):
        currency = self.company_id.currency_id
        buckets = self._active_buckets(self._aggregate(date_to=self.date_to))
        assets = [bucket for bucket in buckets if bucket['account'].account_type in ASSET_TYPES]
        liabilities = [bucket for bucket in buckets if bucket['account'].account_type in LIABILITY_TYPES]
        equity = [bucket for bucket in buckets if bucket['account'].account_type in EQUITY_TYPES]
        asset_total = self._sum(assets, 'balance')
        liability_total = currency.round(sum(-(bucket['balance']) for bucket in liabilities))
        equity_accounts_total = currency.round(sum(-(bucket['balance']) for bucket in equity))

        fiscal_start = self.company_id.compute_fiscalyear_dates(self.date_to)['date_from']
        prior = self._aggregate(date_to=fields.Date.add(fiscal_start, days=-1))
        current = self._aggregate(date_from=fiscal_start, date_to=self.date_to)
        prior_profit = currency.round(sum(
            -(bucket['balance']) for bucket in prior.values()
            if bucket['account'].account_type in PNL_TYPES
        ))
        current_profit = currency.round(sum(
            -(bucket['balance']) for bucket in current.values()
            if bucket['account'].account_type in PNL_TYPES
        ))
        equity_total = currency.round(equity_accounts_total + prior_profit + current_profit)
        difference = currency.round(asset_total - liability_total - equity_total)

        lines = [self._section(self.env._('Assets'))]
        lines.extend(self._account_line(bucket, bucket['balance']) for bucket in assets)
        lines.append(self._total(self.env._('Total assets'), balance=asset_total))
        lines.append(self._section(self.env._('Liabilities')))
        lines.extend(self._account_line(bucket, -bucket['balance']) for bucket in liabilities)
        lines.append(self._total(self.env._('Total liabilities'), balance=liability_total))
        lines.append(self._section(self.env._('Equity')))
        lines.extend(self._account_line(bucket, -bucket['balance']) for bucket in equity)
        if not currency.is_zero(prior_profit):
            lines.append(self._total(self.env._('Prior unclosed profit or loss'), balance=prior_profit))
        lines.append(self._total(self.env._('Current year earnings'), balance=current_profit))
        lines.append(self._total(self.env._('Total equity'), balance=equity_total))
        lines.append(self._total(
            self.env._('Total liabilities and equity'),
            balance=currency.round(liability_total + equity_total),
        ))
        lines.append(self._total(
            self.env._('In balance') if currency.is_zero(difference) else self.env._('Out of balance'),
            balance=difference,
        ))
        return lines

    def _line_values(self):
        self.ensure_one()
        builders = {
            'trial_balance': self._trial_balance_lines,
            'general_ledger': self._general_ledger_lines,
            'profit_loss': self._profit_loss_lines,
            'balance_sheet': self._balance_sheet_lines,
        }
        return builders[self.report_type]()

    def _fill_lines(self):
        for wizard in self:
            wizard.line_ids.unlink()
            commands = []
            for sequence, vals in enumerate(wizard._line_values(), start=1):
                vals.update({
                    'sequence': sequence * 10,
                    'company_id': wizard.company_id.id,
                    'currency_id': wizard.currency_id.id,
                })
                commands.append(Command.create(vals))
            wizard.line_ids = commands

    def _ensure_lines(self):
        self._check_wizard()
        self._fill_lines()
        return True

    def action_view(self):
        self.ensure_one()
        self._ensure_lines()
        return {
            'type': 'ir.actions.act_window',
            'name': self._report_title(),
            'res_model': 'giftshop.account.report.line',
            'view_mode': 'list',
            'domain': [('wizard_id', '=', self.id)],
            'context': {'create': False, 'edit': False, 'delete': False},
            'target': 'current',
        }

    def action_print(self):
        self.ensure_one()
        self._ensure_lines()
        return self.env.ref('giftshop_account_reports.action_report_financial').report_action(self)


class GiftshopAccountReportLine(models.TransientModel):
    _name = 'giftshop.account.report.line'
    _description = 'Financial Statement Line'
    _order = 'sequence, id'

    wizard_id = fields.Many2one(
        comodel_name='giftshop.account.report.wizard',
        string='Report',
        required=True,
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer(string='Sequence')
    kind = fields.Selection(
        selection=[
            ('section', 'Section'),
            ('account', 'Account'),
            ('move', 'Journal Item'),
            ('total', 'Total'),
        ],
        string='Kind',
        required=True,
    )
    account_id = fields.Many2one(
        comodel_name='account.account',
        string='Account',
    )
    name = fields.Char(string='Description', required=True)
    date = fields.Date(string='Date')
    move_name = fields.Char(string='Journal Entry')
    partner_name = fields.Char(string='Partner')
    debit = fields.Monetary(string='Debit', currency_field='currency_id')
    credit = fields.Monetary(string='Credit', currency_field='currency_id')
    balance = fields.Monetary(string='Balance', currency_field='currency_id')
    currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Currency',
        required=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        index=True,
    )
