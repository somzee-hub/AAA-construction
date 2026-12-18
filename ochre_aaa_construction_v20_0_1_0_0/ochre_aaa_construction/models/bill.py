from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import need, has, param, fmt_inr

PASS_MODES = [('as_billed', 'As billed'), ('verified', 'At verified amount'), ('override', 'Director override, as billed')]


class RoadBill(models.Model):
    _name = 'road.bill'
    _description = 'Subcontractor running account (RA) bill'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char('Bill ref.', required=True, copy=False, default='New', readonly=True)
    party_bill_no = fields.Char("Party's bill no.")
    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    contract_id = fields.Many2one('road.contract', string='Work order', required=True, index=True,
                                  domain=[('state', '=', 'approved')], tracking=True)
    site_id = fields.Many2one(related='contract_id.site_id', store=True, index=True)
    partner_id = fields.Many2one(related='contract_id.partner_id', store=True, string='Party', index=True)
    period_from = fields.Date(required=True)
    period_to = fields.Date(required=True)
    line_ids = fields.One2many('road.bill.line', 'bill_id', string='Work billed', copy=True)
    labour_hours_billed = fields.Float('Labour man-hours billed', digits=(10, 1))
    labour_rate_billed = fields.Float('Labour rate billed', digits=(10, 2))
    labour_rate_agreed = fields.Float(related='contract_id.labour_rate_hour', string='Labour rate agreed')
    labour_hours_recorded = fields.Float('Man-hours in muster', compute='_compute_check', digits=(10, 1), compute_sudo=True)
    labour_amount_billed = fields.Float(compute='_compute_billed', store=True, digits=(14, 2))
    labour_amount_verified = fields.Float(compute='_compute_check', digits=(14, 2), compute_sudo=True)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    billed_amount = fields.Monetary('Billed', compute='_compute_billed', store=True, currency_field='currency_id')
    verified_amount = fields.Monetary('Verified', compute='_compute_check', currency_field='currency_id', compute_sudo=True)
    variance_amount = fields.Monetary('Billed above verified', compute='_compute_check', currency_field='currency_id', compute_sudo=True)
    has_variance = fields.Boolean(compute='_compute_check', compute_sudo=True)
    check_notes = fields.Text('What the checks found', compute='_compute_check', compute_sudo=True)

    state = fields.Selection([
        ('draft', 'Entered'), ('to_check', 'Waiting site check'), ('checked', 'Checked by site'),
        ('approved', 'Passed'), ('paid', 'Paid'), ('cancel', 'Cancelled'),
    ], default='draft', required=True, tracking=True, index=True)
    pass_mode = fields.Selection(PASS_MODES, readonly=True, tracking=True)
    entered_by_id = fields.Many2one('res.users', default=lambda s: s.env.user, readonly=True)
    checked_by_id = fields.Many2one('res.users', readonly=True)
    approved_by_id = fields.Many2one('res.users', string='Passed by', readonly=True)
    approved_on = fields.Date('Passed on', readonly=True)

    passed_gross = fields.Monetary('Passed amount', readonly=True, currency_field='currency_id', tracking=True)
    held_back = fields.Monetary('Held back', readonly=True, currency_field='currency_id')
    material_recovery = fields.Monetary(readonly=True, currency_field='currency_id')
    diesel_recovery = fields.Monetary(readonly=True, currency_field='currency_id')
    advance_recovery = fields.Monetary(readonly=True, currency_field='currency_id')
    retention = fields.Monetary(readonly=True, currency_field='currency_id')
    tds = fields.Monetary('TDS', readonly=True, currency_field='currency_id')
    net_payable = fields.Monetary(readonly=True, currency_field='currency_id')
    paid_amount = fields.Monetary('Paid', readonly=True, currency_field='currency_id')
    balance_due = fields.Monetary(compute='_compute_balance', store=True, currency_field='currency_id')
    move_id = fields.Many2one('account.move', string='Vendor bill', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env['ir.sequence'].sudo()
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = seq.next_by_code('road.bill') or 'New'
        return super().create(vals_list)

    def _compute_display_name(self):
        for b in self:
            b.display_name = '%s %s' % (b.name or '', b.partner_id.name or '')

    @api.depends('line_ids.billed_amount', 'labour_hours_billed', 'labour_rate_billed')
    def _compute_billed(self):
        for b in self:
            b.labour_amount_billed = b.labour_hours_billed * b.labour_rate_billed
            b.billed_amount = sum(b.line_ids.mapped('billed_amount')) + b.labour_amount_billed

    @api.depends('net_payable', 'paid_amount')
    def _compute_balance(self):
        for b in self:
            b.balance_due = (b.net_payable or 0.0) - (b.paid_amount or 0.0)

    def _recorded_hours(self):
        self.ensure_one()
        if not (self.site_id and self.partner_id and self.period_from and self.period_to):
            return 0.0
        logs = self.env['road.labour.log'].sudo().search([
            ('site_id', '=', self.site_id.id), ('partner_id', '=', self.partner_id.id),
            ('date', '>=', self.period_from), ('date', '<=', self.period_to)])
        return sum(logs.mapped('hours'))

    def _compute_check(self):
        tol = param(self.env, 'labour_tolerance_pct')
        for b in self:
            notes = []
            verified = 0.0
            for l in b.line_ids:
                verified += l.verified_amount
                if l.rate_over:
                    notes.append('%s: billed rate {:,.2f}, agreed {:,.2f}.'.format(l.billed_rate, l.agreed_rate) % l.name)
                if l.qty_over:
                    notes.append('%s: billed {:,.0f} %s, measured and not yet passed {:,.0f} %s.'.format(l.billed_qty, l.allowed_qty)
                                 % (l.name, l.uom or '', l.uom or ''))
            rec = b._recorded_hours() if isinstance(b.id, int) else 0.0
            b.labour_hours_recorded = rec
            lab = 0.0
            if b.labour_hours_billed:
                allowed_h = min(b.labour_hours_billed, rec * (1 + tol / 100.0))
                agreed = b.labour_rate_agreed or b.labour_rate_billed
                allowed_r = min(b.labour_rate_billed, agreed)
                lab = allowed_h * allowed_r
                if b.labour_hours_billed > rec * (1 + tol / 100.0):
                    notes.append('Labour: billed {:,.0f} man-hours, muster shows {:,.0f}.'.format(b.labour_hours_billed, rec))
                if b.labour_rate_billed > agreed + 0.001:
                    notes.append('Labour: billed rate %.2f per man-hour, agreed %.2f.' % (b.labour_rate_billed, agreed))
            b.labour_amount_verified = lab
            verified += lab
            b.verified_amount = verified
            b.variance_amount = b.billed_amount - verified
            b.has_variance = b.variance_amount > param(self.env, 'bill_variance_tolerance')
            b.check_notes = '\n'.join(notes) if notes else 'Billed quantities, rates and hours match the records.'

    # ------------------------------------------------------------ workflow
    def action_submit(self):
        need(self.env, ['group_acc'], 'enter subcontractor bills (Accounts)')
        for b in self:
            if not b.line_ids and not b.labour_hours_billed:
                raise UserError('Enter the billed items or labour hours.')
            if b.period_to < b.period_from:
                raise UserError('Period end is before period start.')
            b.state = 'to_check'
            if b.site_id.engineer_id:
                b.activity_schedule('mail.mail_activity_data_todo', user_id=b.site_id.engineer_id.id,
                                    summary='Check RA bill %s against site records' % b.name)
        return True

    def action_check(self):
        need(self.env, ['group_site'], 'check a bill at site')
        for b in self:
            if b.state != 'to_check':
                raise UserError('Only a bill waiting site check can be checked.')
            if not self.env.su and not has(self.env.user, 'group_pm') and b.site_id.engineer_id != self.env.user:
                raise UserError('Only the engineer of %s or the Project Head can check this bill.' % b.site_id.code)
            missing = [l.name for l in b.line_ids if l.billed_qty and not l.measured_upto]
            if missing:
                raise UserError('No measurement recorded up to %s for:\n- %s\nRecord the measurement first.'
                                % (b.period_to, '\n- '.join(missing)))
            b.write({'state': 'checked', 'checked_by_id': self.env.user.id})
            b.activity_ids.action_feedback(feedback='Checked at site')
            b.message_post(body='Checked at site by %s. %s' % (self.env.user.name, b.check_notes))
        return True

    def _approval_rights(self):
        if self.env.su:
            return
        user = self.env.user
        for b in self:
            if b.state != 'checked':
                raise UserError('Bill %s must be checked at site before it is passed.' % b.name)
            if not has(user, 'group_acc_head'):
                raise UserError('Only the Accounts Head or a Director can pass bills.')
            if b.entered_by_id == user:
                raise UserError('You entered bill %s. Someone else must pass it.' % b.name)
            limit = param(self.env, 'bill_approval_limit')
            if b.billed_amount > limit and not has(user, 'group_director'):
                raise UserError('Bills above %s need a Director. This one is %s.' % (fmt_inr(limit), fmt_inr(b.billed_amount)))

    def action_approve(self):
        self._approval_rights()
        for b in self:
            if b.has_variance:
                raise UserError(
                    'Bill %s is %s above what the records support:\n- %s\n\n'
                    'Use Pass at Verified Amount, or a Director can override and pay as billed.'
                    % (b.name, fmt_inr(b.variance_amount), b.check_notes.replace('\n', '\n- ')))
            b._do_pass('as_billed')
        return True

    def action_pass_verified(self):
        self._approval_rights()
        for b in self:
            b._do_pass('verified' if b.has_variance else 'as_billed')
        return True

    def action_override(self):
        self.ensure_one()
        if self.state != 'checked':
            raise UserError('Bill must be checked at site first.')
        return self.env['road.override.wizard'].open_for(self, 'pay as billed')

    def _apply_override(self, gate, reason):
        self._do_pass('override')

    def _do_pass(self, mode):
        self.ensure_one()
        b = self.sudo()
        notes = b.check_notes
        lines = []
        for l in b.line_ids:
            if mode == 'verified':
                l.write({'passed_qty': l.allowed_qty, 'passed_amount': l.verified_amount})
            else:
                l.write({'passed_qty': l.billed_qty, 'passed_amount': l.billed_amount})
            lines.append(l)
        labour = b.labour_amount_verified if mode == 'verified' else b.labour_amount_billed
        gross = sum(b.line_ids.mapped('passed_amount')) + labour
        c = b.contract_id
        c.invalidate_recordset()
        mats = self.env['road.material.issue'].sudo().search([
            ('contract_id', '=', c.id), ('chargeable', '=', True), ('state', '=', 'issued'),
            ('recovered_bill_id', '=', False), ('date', '<=', b.period_to)])
        dsl = self.env['road.diesel.log'].sudo().search([
            ('contract_id', '=', c.id), ('chargeable', '=', True),
            ('recovered_bill_id', '=', False), ('date', '<=', b.period_to)])
        mat_rec = sum(mats.mapped('amount'))
        dsl_rec = sum(dsl.mapped('amount'))
        retention = round(gross * c.retention_pct / 100.0, 2)
        tds = round(gross * c.tds_pct / 100.0, 2)
        adv = min(c.advance_outstanding, gross * param(self.env, 'advance_recovery_pct') / 100.0)
        room = gross - mat_rec - dsl_rec - retention - tds
        adv = max(min(adv, room), 0.0)
        net = gross - mat_rec - dsl_rec - retention - tds - adv
        b.write({
            'state': 'approved', 'pass_mode': mode, 'approved_by_id': self.env.user.id,
            'approved_on': fields.Date.context_today(b), 'passed_gross': gross,
            'held_back': b.billed_amount - gross, 'material_recovery': mat_rec, 'diesel_recovery': dsl_rec,
            'advance_recovery': adv, 'retention': retention, 'tds': tds, 'net_payable': net,
        })
        mats.write({'recovered_bill_id': b.id})
        dsl.write({'recovered_bill_id': b.id})
        msg = {'as_billed': 'Passed as billed.', 'verified': 'Passed at the verified amount. Cut %s. %s' % (fmt_inr(b.held_back), notes),
               'override': 'Passed as billed on Director override. Records supported %s less.' % fmt_inr(b.variance_amount)}[mode]
        b.message_post(body='%s Net payable %s after recoveries.' % (msg, fmt_inr(net)))
        if net <= 1:
            b.state = 'paid'

    def _update_paid(self):
        for b in self.sudo():
            pays = self.env['road.advance'].sudo().search([('bill_id', '=', b.id), ('state', '=', 'posted'), ('kind', '=', 'payment')])
            b.paid_amount = sum(pays.mapped('amount'))
            if b.state in ('approved', 'paid'):
                b.state = 'paid' if b.net_payable - b.paid_amount <= 1 else 'approved'

    def action_cancel(self):
        need(self.env, ['group_acc_head'], 'cancel a bill')
        for b in self:
            if b.state in ('approved', 'paid'):
                raise UserError('A passed bill cannot be cancelled here. Reverse it in accounts.')
            b.state = 'cancel'

    def action_reset(self):
        need(self.env, ['group_acc'], 'send a bill back')
        for b in self:
            if b.state not in ('to_check', 'checked'):
                raise UserError('Only a bill not yet passed can be sent back.')
            b.state = 'draft'

    def action_pay(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'road.advance', 'view_mode': 'form', 'target': 'new',
                'context': {'default_kind': 'payment', 'default_contract_id': self.contract_id.id,
                            'default_bill_id': self.id, 'default_amount': self.balance_due}}

    def action_create_vendor_bill(self):
        need(self.env, ['group_acc'], 'create vendor bills')
        for b in self:
            if b.state not in ('approved', 'paid') or b.move_id:
                continue
            b.site_id._ensure_analytic()
            dist = {str(b.site_id.sudo().analytic_account_id.id): 100}
            vals = [(0, 0, {'name': 'RA bill %s, %s, %s to %s' % (b.party_bill_no or b.name, b.site_id.code, b.period_from, b.period_to),
                            'quantity': 1, 'price_unit': b.passed_gross, 'analytic_distribution': dist, 'tax_ids': [(6, 0, [])]})]
            if b.material_recovery:
                vals.append((0, 0, {'name': 'Less material issued, recovered', 'quantity': 1, 'price_unit': -b.material_recovery,
                                    'analytic_distribution': dist, 'tax_ids': [(6, 0, [])]}))
            if b.diesel_recovery:
                vals.append((0, 0, {'name': 'Less diesel issued, recovered', 'quantity': 1, 'price_unit': -b.diesel_recovery,
                                    'analytic_distribution': dist, 'tax_ids': [(6, 0, [])]}))
            move = self.env['account.move'].create({
                'move_type': 'in_invoice', 'partner_id': b.partner_id.id, 'invoice_date': b.date,
                'ref': b.party_bill_no or b.name, 'invoice_line_ids': vals,
            })
            b.move_id = move
            b.message_post(body='Vendor bill %s created in Accounting (draft).' % (move.name or move.id))
        return self.action_open_vendor_bill()

    def action_open_vendor_bill(self):
        self.ensure_one()
        if not self.move_id:
            return True
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'res_id': self.move_id.id, 'view_mode': 'form'}

    def action_print(self):
        return self.env.ref('ochre_aaa_construction.action_report_bill').report_action(self)


class RoadBillLine(models.Model):
    _name = 'road.bill.line'
    _description = 'Item billed in an RA bill'
    _order = 'bill_id, id'

    bill_id = fields.Many2one('road.bill', required=True, ondelete='cascade', index=True)
    contract_line_id = fields.Many2one('road.contract.line', string='Agreed item', required=True,
                                       domain="[('contract_id', '=', parent.contract_id)]")
    name = fields.Char(related='contract_line_id.name', string='Item')
    uom = fields.Char(related='contract_line_id.uom', string='Unit')
    agreed_rate = fields.Float(related='contract_line_id.agreed_rate')
    billed_qty = fields.Float('Billed quantity', digits=(12, 2))
    billed_rate = fields.Float('Billed rate', digits=(12, 2))
    billed_amount = fields.Float(compute='_compute_amount', store=True, digits=(14, 2))
    measured_upto = fields.Float('Measured to period end', compute='_compute_verify', digits=(12, 2), compute_sudo=True)
    passed_before = fields.Float('Passed in earlier bills', compute='_compute_verify', digits=(12, 2), compute_sudo=True)
    allowed_qty = fields.Float('Quantity supported', compute='_compute_verify', digits=(12, 2), compute_sudo=True)
    verified_amount = fields.Float(compute='_compute_verify', digits=(14, 2), compute_sudo=True)
    qty_over = fields.Boolean(compute='_compute_verify', compute_sudo=True)
    rate_over = fields.Boolean(compute='_compute_verify', compute_sudo=True)
    passed_qty = fields.Float(readonly=True, digits=(12, 2))
    passed_amount = fields.Float(readonly=True, digits=(14, 2))

    @api.depends('billed_qty', 'billed_rate')
    def _compute_amount(self):
        for l in self:
            l.billed_amount = l.billed_qty * l.billed_rate

    @api.onchange('contract_line_id')
    def _onchange_line(self):
        if self.contract_line_id and not self.billed_rate:
            self.billed_rate = self.contract_line_id.agreed_rate

    def _compute_verify(self):
        for l in self:
            measured = before = 0.0
            if l.contract_line_id and l.bill_id.period_to:
                ms = self.env['road.measurement'].sudo().search([
                    ('contract_line_id', '=', l.contract_line_id.id), ('date', '<=', l.bill_id.period_to)])
                measured = sum(ms.mapped('qty'))
                dom = [('contract_line_id', '=', l.contract_line_id.id), ('bill_id.state', 'in', ('approved', 'paid'))]
                if isinstance(l.bill_id.id, int):
                    dom.append(('bill_id', '!=', l.bill_id.id))
                before = sum(self.env['road.bill.line'].sudo().search(dom).mapped('passed_qty'))
            l.measured_upto = measured
            l.passed_before = before
            l.allowed_qty = max(min(l.billed_qty, measured - before), 0.0)
            rate = min(l.billed_rate, l.agreed_rate) if l.agreed_rate else l.billed_rate
            l.verified_amount = l.allowed_qty * rate
            l.qty_over = l.billed_qty > l.allowed_qty + 0.005
            l.rate_over = bool(l.agreed_rate and l.billed_rate > l.agreed_rate + 0.001)
