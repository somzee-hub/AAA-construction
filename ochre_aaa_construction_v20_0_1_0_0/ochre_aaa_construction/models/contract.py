from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import need, has, param, fmt_inr

BASIS = [
    ('company_free', 'Company supplies, not recovered'),
    ('company_recover', 'Company supplies, recovered from bill'),
    ('party_own', 'Party brings own'),
]


class RoadContract(models.Model):
    _name = 'road.contract'
    _description = 'Work order to a subcontractor (party)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char('Work order', required=True, copy=False, default='New', readonly=True)
    site_id = fields.Many2one('road.site', required=True, index=True, tracking=True)
    engineer_id = fields.Many2one(related='site_id.engineer_id', store=True, string='Engineer of site')
    partner_id = fields.Many2one('res.partner', string='Party', required=True, index=True, tracking=True,
                                 domain=[('is_road_party', '=', True)])
    section_id = fields.Many2one('road.site.section', string='Stretch', domain="[('site_id', '=', site_id)]")
    work_type_id = fields.Many2one('road.work.type', string='Main work', required=True)
    date = fields.Date(required=True, default=fields.Date.context_today)
    line_ids = fields.One2many('road.contract.line', 'contract_id', string='Agreed items', copy=True)
    labour_rate_hour = fields.Float('Labour rate per man-hour', help='For labour supplied on hire, billed by the hour.')
    material_basis = fields.Selection(BASIS, required=True, default='company_recover')
    diesel_basis = fields.Selection(BASIS, required=True, default='company_recover')
    advance_limit_pct = fields.Float('Advance limit %', default=lambda s: param(s.env, 'advance_limit_pct'))
    retention_pct = fields.Float('Retention %', default=lambda s: param(s.env, 'retention_pct'))
    tds_pct = fields.Float('TDS %', default=lambda s: param(s.env, 'tds_pct'))
    terms = fields.Text('Negotiated terms')
    state = fields.Selection([
        ('draft', 'Draft'), ('to_approve', 'Waiting approval'), ('approved', 'Approved'),
        ('closed', 'Closed'), ('cancel', 'Cancelled'),
    ], default='draft', required=True, tracking=True)
    raised_by_id = fields.Many2one('res.users', string='Raised by', default=lambda s: s.env.user, readonly=True)
    approved_by_id = fields.Many2one('res.users', string='Approved by', readonly=True, tracking=True)
    approved_on = fields.Date(readonly=True)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)

    value = fields.Monetary('Work order value', compute='_compute_value', store=True, currency_field='currency_id')
    advance_given = fields.Monetary(compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    advance_recovered = fields.Monetary(compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    advance_outstanding = fields.Monetary(compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    advance_age_days = fields.Integer('Oldest open advance (days)', compute='_compute_ledger', compute_sudo=True)
    material_chargeable = fields.Monetary('Material issued, chargeable', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    diesel_chargeable = fields.Monetary('Diesel issued, chargeable', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    material_free = fields.Monetary('Material issued, not chargeable', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    recovered_material = fields.Monetary(compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    recovered_diesel = fields.Monetary(compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    billed_gross = fields.Monetary('Billed by party', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    passed_gross = fields.Monetary('Passed', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    held_back = fields.Monetary('Held back by checks', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    net_payable = fields.Monetary('Net payable on passed bills', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    paid = fields.Monetary('Paid against bills', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    retention_held = fields.Monetary(compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    balance = fields.Monetary('Balance due to party', compute='_compute_ledger', currency_field='currency_id', compute_sudo=True)
    bill_ids = fields.One2many('road.bill', 'contract_id', string='Bills')
    advance_ids = fields.One2many('road.advance', 'contract_id', string='Advances and payments')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].sudo().next_by_code('road.contract') or 'New'
        return super().create(vals_list)

    def _compute_display_name(self):
        for c in self:
            c.display_name = '%s %s' % (c.name or '', c.partner_id.name or '')

    @api.depends('line_ids.amount')
    def _compute_value(self):
        for c in self:
            c.value = sum(c.line_ids.mapped('amount'))

    def _compute_ledger(self):
        today = fields.Date.context_today(self)
        for c in self:
            if not isinstance(c.id, int):
                for f in ('advance_given', 'advance_recovered', 'advance_outstanding', 'advance_age_days',
                          'material_chargeable', 'diesel_chargeable', 'material_free', 'recovered_material',
                          'recovered_diesel', 'billed_gross', 'passed_gross', 'held_back', 'net_payable',
                          'paid', 'retention_held', 'balance'):
                    c[f] = 0
                continue
            adv = self.env['road.advance'].search([('contract_id', '=', c.id), ('state', '=', 'posted')])
            advances = adv.filtered(lambda a: a.kind == 'advance')
            payments = adv.filtered(lambda a: a.kind == 'payment')
            bills = self.env['road.bill'].search([('contract_id', '=', c.id), ('state', 'in', ('approved', 'paid'))])
            all_bills = self.env['road.bill'].search([('contract_id', '=', c.id), ('state', '!=', 'cancel')])
            mats = self.env['road.material.issue'].search([('contract_id', '=', c.id), ('state', '=', 'issued')])
            dsl = self.env['road.diesel.log'].search([('contract_id', '=', c.id), ('chargeable', '=', True)])
            c.advance_given = sum(advances.mapped('amount'))
            c.advance_recovered = sum(bills.mapped('advance_recovery'))
            c.advance_outstanding = c.advance_given - c.advance_recovered
            if c.advance_outstanding > 1 and advances:
                c.advance_age_days = (today - min(advances.mapped('date'))).days
            else:
                c.advance_age_days = 0
            c.material_chargeable = sum(mats.filtered('chargeable').mapped('amount'))
            c.material_free = sum(mats.filtered(lambda m: not m.chargeable).mapped('amount'))
            c.diesel_chargeable = sum(dsl.mapped('amount'))
            c.recovered_material = sum(bills.mapped('material_recovery'))
            c.recovered_diesel = sum(bills.mapped('diesel_recovery'))
            c.billed_gross = sum(all_bills.filtered(lambda b: b.state not in ('draft',)).mapped('billed_amount'))
            c.passed_gross = sum(bills.mapped('passed_gross'))
            c.held_back = sum(bills.mapped('billed_amount')) - c.passed_gross
            c.net_payable = sum(bills.mapped('net_payable'))
            c.paid = sum(payments.mapped('amount'))
            c.retention_held = sum(bills.mapped('retention'))
            c.balance = c.net_payable - c.paid

    # ------------------------------------------------------------ workflow
    def action_submit(self):
        for c in self:
            need(self.env, ['group_pm', 'group_site'], 'raise a work order')
            if not c.line_ids:
                raise UserError('Add at least one agreed item with rate and quantity.')
            if any(l.agreed_rate <= 0 or l.agreed_qty <= 0 for l in c.line_ids):
                raise UserError('Every agreed item needs a rate and a quantity.')
            c.state = 'to_approve'
            c.raised_by_id = self.env.user if not self.env.su else c.raised_by_id
            c.message_post(body='Work order of %s sent for approval.' % fmt_inr(c.value))
        return True

    def action_approve(self):
        limit = param(self.env, 'contract_approval_limit')
        for c in self:
            if c.state != 'to_approve':
                raise UserError('Only a work order waiting approval can be approved.')
            user = self.env.user
            if not self.env.su:
                if c.raised_by_id == user:
                    raise UserError('You raised this work order. Someone else must approve it.')
                if c.value > limit and not has(user, 'group_director'):
                    raise UserError('Work orders above %s need a Director. This one is %s.' % (fmt_inr(limit), fmt_inr(c.value)))
                if not (has(user, 'group_pm')):
                    raise UserError('Only the Project Head or a Director can approve work orders.')
            c.write({'state': 'approved', 'approved_by_id': user.id, 'approved_on': fields.Date.context_today(c)})
            c.message_post(body='Approved by %s.' % user.name)
        return True

    def action_reject(self):
        need(self.env, ['group_pm'], 'send a work order back')
        self.write({'state': 'draft'})

    def action_close(self):
        need(self.env, ['group_pm'], 'close a work order')
        for c in self:
            if c.balance > 1 or c.advance_outstanding > 1:
                raise UserError('Work order %s still has %s due to the party and %s advance outstanding.'
                                % (c.name, fmt_inr(c.balance), fmt_inr(c.advance_outstanding)))
            c.state = 'closed'

    def action_cancel(self):
        need(self.env, ['group_pm'], 'cancel a work order')
        self.write({'state': 'cancel'})

    def action_print_statement(self):
        return self.env.ref('ochre_aaa_construction.action_report_party_statement').report_action(self)


class RoadContractLine(models.Model):
    _name = 'road.contract.line'
    _description = 'Agreed item of a work order'
    _order = 'contract_id, sequence, id'

    contract_id = fields.Many2one('road.contract', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    work_type_id = fields.Many2one('road.work.type', required=True)
    name = fields.Char('Description', required=True)
    uom = fields.Char('Unit', required=True)
    agreed_qty = fields.Float('Agreed quantity', digits=(12, 2))
    agreed_rate = fields.Float('Agreed rate', digits=(12, 2))
    amount = fields.Float(compute='_compute_amount', store=True, digits=(14, 2))
    measured_qty = fields.Float('Measured to date', compute='_compute_progress', digits=(12, 2), compute_sudo=True)
    passed_qty = fields.Float('Passed in bills', compute='_compute_progress', digits=(12, 2), compute_sudo=True)

    @api.depends('agreed_qty', 'agreed_rate')
    def _compute_amount(self):
        for l in self:
            l.amount = l.agreed_qty * l.agreed_rate

    def _compute_progress(self):
        for l in self:
            if not isinstance(l.id, int):
                l.measured_qty = l.passed_qty = 0
                continue
            l.measured_qty = sum(self.env['road.measurement'].search([('contract_line_id', '=', l.id)]).mapped('qty'))
            bl = self.env['road.bill.line'].search([('contract_line_id', '=', l.id),
                                                    ('bill_id.state', 'in', ('approved', 'paid'))])
            l.passed_qty = sum(bl.mapped('passed_qty'))

    @api.onchange('work_type_id')
    def _onchange_work_type(self):
        if self.work_type_id:
            self.uom = self.work_type_id.uom
            if not self.name:
                self.name = self.work_type_id.name

    def _compute_display_name(self):
        for l in self:
            l.display_name = '%s (%s @ %.2f)' % (l.name or '', l.uom or '', l.agreed_rate or 0)
