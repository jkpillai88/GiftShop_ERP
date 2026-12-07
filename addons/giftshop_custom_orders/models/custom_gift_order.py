from odoo import api, fields, models


class GiftshopCustomOrder(models.Model):
    _name = 'giftshop.custom.order'
    _description = 'Custom Gift Order'
    _order = 'required_date, id desc'
    _check_company_auto = True

    _name_company_uniq = models.Constraint(
        'unique (name, company_id)',
        'The order reference must be unique per company.',
    )

    name = fields.Char(
        string='Order Reference',
        required=True,
        copy=False,
        readonly=True,
        index=True,
        default=lambda self: self.env._('New'),
    )
    partner_id = fields.Many2one(
        comodel_name='res.partner',
        string='Customer',
        required=True,
        index=True,
        check_company=True,
    )
    recipient_name = fields.Char(
        string='Recipient Name',
    )
    recipient_phone = fields.Char(
        string='Recipient Phone',
    )
    occasion = fields.Selection(
        selection=[
            ('birthday', 'Birthday'),
            ('wedding', 'Wedding'),
            ('anniversary', 'Anniversary'),
            ('graduation', 'Graduation'),
            ('corporate', 'Corporate'),
            ('other', 'Other'),
        ],
        string='Occasion',
    )
    gift_message = fields.Text(
        string='Gift Message',
        help='Message from the customer to print on the gift.',
    )
    customization_details = fields.Text(
        string='Customization Details',
    )
    required_date = fields.Date(
        string='Required Date',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('in_progress', 'In Progress'),
            ('ready', 'Ready'),
            ('delivered', 'Delivered'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        required=True,
        default='draft',
        copy=False,
        index=True,
    )
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        index=True,
        default=lambda self: self.env.company,
    )
    sale_order_id = fields.Many2one(
        comodel_name='sale.order',
        string='Sales Order',
        check_company=True,
        index=True,
    )
    notes = fields.Text(
        string='Internal Notes',
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', self.env._('New')) == self.env._('New'):
                vals['name'] = self.env['ir.sequence'].with_company(
                    vals.get('company_id')
                ).next_by_code('giftshop.custom.order') or self.env._('New')
        return super().create(vals_list)

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.sale_order_id and self.sale_order_id.partner_id != self.partner_id:
            self.sale_order_id = False

    def action_confirm(self):
        self.filtered(lambda order: order.state == 'draft').write({'state': 'confirmed'})

    def action_start(self):
        self.filtered(lambda order: order.state == 'confirmed').write({'state': 'in_progress'})

    def action_ready(self):
        self.filtered(lambda order: order.state == 'in_progress').write({'state': 'ready'})

    def action_deliver(self):
        self.filtered(lambda order: order.state == 'ready').write({'state': 'delivered'})

    def action_cancel(self):
        self.filtered(
            lambda order: order.state not in ('delivered', 'cancelled')
        ).write({'state': 'cancelled'})

    def action_draft(self):
        self.filtered(lambda order: order.state == 'cancelled').write({'state': 'draft'})
