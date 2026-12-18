from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .common import need, has, param, fmt_inr


class RoadMeasurement(models.Model):
    _name = 'road.measurement'
    _description = 'Measurement book entry'
    _order = 'date desc, id desc'

    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    site_id = fields.Many2one('road.site', required=True, index=True)
    contract_id = fields.Many2one('road.contract', string='Work order', required=True, index=True,
                                  domain="[('site_id', '=', site_id), ('state', '=', 'approved')]")
    partner_id = fields.Many2one(related='contract_id.partner_id', store=True, string='Party')
    contract_line_id = fields.Many2one('road.contract.line', string='Item', required=True,
                                       domain="[('contract_id', '=', contract_id)]")
    uom = fields.Char(related='contract_line_id.uom')
    ch_from = fields.Float('From km', digits=(10, 3))
    ch_to = fields.Float('To km', digits=(10, 3))
    qty = fields.Float('Quantity done', required=True, digits=(12, 2))
    recorded_by_id = fields.Many2one('res.users', default=lambda s: s.env.user, readonly=True)
    note = fields.Char()

    @api.constrains('contract_id', 'site_id')
    def _check_site(self):
        for m in self:
            if m.contract_id.site_id != m.site_id:
                raise ValidationError('The work order belongs to another site.')


class RoadMaterialIssue(models.Model):
    _name = 'road.material.issue'
    _description = 'Material sent to site'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char('Issue no.', required=True, copy=False, default='New', readonly=True)
    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    site_id = fields.Many2one('road.site', required=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Party', domain=[('is_road_party', '=', True)],
                                 help='Leave empty for material used in own (departmental) work.')
    contract_id = fields.Many2one('road.contract', string='Work order',
                                  domain="[('site_id', '=', site_id), ('partner_id', '=', partner_id)]")
    product_id = fields.Many2one('product.product', string='Material', required=True)
    uom_name = fields.Char(related='product_id.uom_id.name', string='Unit')
    qty = fields.Float('Quantity', required=True, digits=(12, 2))
    rate = fields.Float(digits=(12, 2))
    amount = fields.Float(compute='_compute_amount', store=True, digits=(14, 2))
    chargeable = fields.Boolean('Recover from party')
    challan_no = fields.Char('Challan')
    vehicle_no = fields.Char('Vehicle')
    state = fields.Selection([('draft', 'Draft'), ('issued', 'Issued'), ('cancel', 'Cancelled')],
                             default='draft', required=True, tracking=True)
    recovered_bill_id = fields.Many2one('road.bill', string='Recovered in bill', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env['ir.sequence'].sudo()
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = seq.next_by_code('road.material.issue') or 'New'
        return super().create(vals_list)

    @api.depends('qty', 'rate')
    def _compute_amount(self):
        for r in self:
            r.amount = r.qty * r.rate

    @api.onchange('product_id')
    def _onchange_product(self):
        if self.product_id:
            self.rate = self.product_id.standard_price

    @api.onchange('partner_id', 'site_id')
    def _onchange_partner(self):
        if self.partner_id and self.site_id:
            c = self.env['road.contract'].search([('site_id', '=', self.site_id.id), ('partner_id', '=', self.partner_id.id),
                                                  ('state', '=', 'approved')], limit=1)
            self.contract_id = c
            self.chargeable = bool(c and c.material_basis == 'company_recover')

    def action_issue(self):
        need(self.env, ['group_store', 'group_site', 'group_pm'], 'issue material')
        for r in self:
            if r.state != 'draft':
                continue
            if r.qty <= 0 or r.rate <= 0:
                raise UserError('Enter quantity and rate.')
            if r.partner_id:
                c = r.contract_id or self.env['road.contract'].sudo().search([
                    ('site_id', '=', r.site_id.id), ('partner_id', '=', r.partner_id.id), ('state', '=', 'approved')], limit=1)
                if not c or c.state != 'approved':
                    raise UserError('%s has no approved work order at %s. Material cannot go to a party without one.'
                                    % (r.partner_id.name, r.site_id.code))
                if c.material_basis == 'party_own':
                    raise UserError('Work order %s says %s brings own material.' % (c.name, r.partner_id.name))
                r.contract_id = c
                r.chargeable = c.material_basis == 'company_recover'
            r.state = 'issued'
        return True

    def action_cancel(self):
        need(self.env, ['group_store', 'group_pm'], 'cancel a material issue')
        if self.filtered('recovered_bill_id'):
            raise UserError('Already recovered in a bill.')
        self.write({'state': 'cancel'})


class RoadDieselLog(models.Model):
    _name = 'road.diesel.log'
    _description = 'Daily diesel and machine log'
    _order = 'date desc, id desc'

    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    site_id = fields.Many2one('road.site', required=True, index=True)
    machine_id = fields.Many2one('road.machine', required=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Working for party', domain=[('is_road_party', '=', True)])
    contract_id = fields.Many2one('road.contract', string='Work order',
                                  domain="[('site_id', '=', site_id), ('partner_id', '=', partner_id)]")
    meter_open = fields.Float('Hour meter start', digits=(10, 1))
    meter_close = fields.Float('Hour meter end', digits=(10, 1))
    hours = fields.Float('Hours run', compute='_compute_figures', store=True, digits=(10, 1))
    litres = fields.Float('Diesel issued (litres)', digits=(10, 1))
    rate = fields.Float('Rate per litre', default=lambda s: param(s.env, 'diesel_rate'), digits=(10, 2))
    amount = fields.Float('Diesel cost', compute='_compute_figures', store=True, digits=(12, 2))
    hire_amount = fields.Float('Hire cost', compute='_compute_figures', store=True, digits=(12, 2))
    day_cost = fields.Float('Running cost of the day', compute='_compute_figures', store=True, digits=(12, 2))
    lph = fields.Float('Litres per hour', compute='_compute_figures', store=True, digits=(10, 2))
    norm = fields.Float('Norm', compute='_compute_figures', store=True, digits=(10, 2))
    excess = fields.Boolean('Above norm', compute='_compute_figures', store=True)
    chargeable = fields.Boolean('Recover from party')
    recovered_bill_id = fields.Many2one('road.bill', string='Recovered in bill', readonly=True, copy=False)
    note = fields.Char()

    @api.depends('meter_open', 'meter_close', 'litres', 'rate', 'machine_id.fuel_norm',
                 'machine_id.hire_rate_hour', 'machine_id.ownership')
    def _compute_figures(self):
        tol = param(self.env, 'diesel_tolerance_pct')
        for r in self:
            r.hours = max((r.meter_close or 0) - (r.meter_open or 0), 0.0)
            r.amount = (r.litres or 0) * (r.rate or 0)
            r.hire_amount = r.hours * r.machine_id.hire_rate_hour if r.machine_id.ownership == 'hired' else 0.0
            r.day_cost = r.amount + r.hire_amount
            r.lph = (r.litres / r.hours) if r.hours else 0.0
            r.norm = r.machine_id.fuel_norm
            r.excess = bool((r.litres and not r.hours) or (r.norm and r.lph > r.norm * (1 + tol / 100.0)))

    @api.constrains('meter_open', 'meter_close')
    def _check_meter(self):
        for r in self:
            if r.meter_close and r.meter_close < r.meter_open:
                raise ValidationError('Hour meter end cannot be below the start reading (%s).' % r.machine_id.code)
            if r.meter_close - r.meter_open > 24:
                raise ValidationError('More than 24 hours in a day on %s. Check the meter readings.' % r.machine_id.code)

    @api.constrains('partner_id', 'site_id', 'chargeable')
    def _check_party(self):
        for r in self:
            if r.partner_id and not self.env.context.get('road_skip_party_check'):
                c = self.env['road.contract'].sudo().search([('site_id', '=', r.site_id.id), ('partner_id', '=', r.partner_id.id),
                                                             ('state', '=', 'approved')], limit=1)
                if not c:
                    raise ValidationError('%s has no approved work order at %s. Diesel cannot be issued against them.'
                                          % (r.partner_id.name, r.site_id.code))

    @api.onchange('machine_id')
    def _onchange_machine(self):
        if self.machine_id and not self.meter_open:
            last = self.search([('machine_id', '=', self.machine_id.id)], order='date desc, id desc', limit=1)
            self.meter_open = last.meter_close

    @api.onchange('partner_id', 'site_id')
    def _onchange_partner(self):
        if self.partner_id and self.site_id:
            c = self.env['road.contract'].search([('site_id', '=', self.site_id.id), ('partner_id', '=', self.partner_id.id),
                                                  ('state', '=', 'approved')], limit=1)
            self.contract_id = c
            self.chargeable = bool(c and c.diesel_basis == 'company_recover')


class RoadLabourLog(models.Model):
    _name = 'road.labour.log'
    _description = 'Daily labour muster'
    _order = 'date desc, id desc'

    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    site_id = fields.Many2one('road.site', required=True, index=True)
    partner_id = fields.Many2one('res.partner', string='Party', domain=[('is_road_party', '=', True)],
                                 help='Leave empty for own (departmental) labour.')
    contract_id = fields.Many2one('road.contract', string='Work order',
                                  domain="[('site_id', '=', site_id), ('partner_id', '=', partner_id)]")
    category = fields.Selection([('skilled', 'Skilled'), ('semi', 'Semi-skilled'), ('unskilled', 'Unskilled'),
                                 ('mason', 'Mason'), ('operator', 'Operator')], required=True, default='unskilled')
    headcount = fields.Integer(required=True, default=1)
    hours = fields.Float('Man-hours', required=True, digits=(10, 1))
    rate_hour = fields.Float('Rate per man-hour (own labour)', digits=(10, 2))
    amount = fields.Float('Own labour cost', compute='_compute_amount', store=True, digits=(12, 2))
    recorded_by_id = fields.Many2one('res.users', default=lambda s: s.env.user, readonly=True)
    note = fields.Char()

    @api.depends('hours', 'rate_hour', 'partner_id')
    def _compute_amount(self):
        for r in self:
            r.amount = 0.0 if r.partner_id else r.hours * r.rate_hour

    @api.constrains('hours', 'headcount')
    def _check_hours(self):
        for r in self:
            if r.headcount and r.hours > r.headcount * 16:
                raise ValidationError('%d people cannot work %.0f man-hours in a day.' % (r.headcount, r.hours))


class RoadAdvance(models.Model):
    _name = 'road.advance'
    _description = 'Advance or payment to a party'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char(required=True, copy=False, default='New', readonly=True)
    kind = fields.Selection([('advance', 'Advance'), ('payment', 'Payment against bill')], required=True, default='advance')
    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    contract_id = fields.Many2one('road.contract', string='Work order', required=True, index=True,
                                  domain=[('state', '=', 'approved')])
    site_id = fields.Many2one(related='contract_id.site_id', store=True, index=True)
    partner_id = fields.Many2one(related='contract_id.partner_id', store=True, string='Party')
    bill_id = fields.Many2one('road.bill', string='Against bill', domain="[('contract_id', '=', contract_id), ('state', '=', 'approved')]")
    amount = fields.Float(required=True, digits=(14, 2))
    mode = fields.Selection([('neft', 'NEFT'), ('rtgs', 'RTGS'), ('cheque', 'Cheque'), ('cash', 'Cash')],
                            required=True, default='neft')
    reference = fields.Char('UTR / cheque no.')
    purpose = fields.Char()
    state = fields.Selection([('draft', 'Draft'), ('posted', 'Posted'), ('cancel', 'Cancelled')],
                             default='draft', required=True, tracking=True)
    posted_by_id = fields.Many2one('res.users', readonly=True)
    overridden = fields.Boolean(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env['ir.sequence'].sudo()
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                code = 'road.payment' if vals.get('kind') == 'payment' else 'road.advance'
                vals['name'] = seq.next_by_code(code) or 'New'
        return super().create(vals_list)

    def _open_points(self):
        self.ensure_one()
        pts = []
        c = self.contract_id.sudo()
        c.invalidate_recordset()
        if c.state != 'approved':
            pts.append('Work order %s is not approved.' % c.name)
        if self.amount <= 0:
            pts.append('Amount must be above zero.')
        if self.mode == 'cash' and self.amount > param(self.env, 'cash_limit'):
            pts.append('Cash of %s is above the %s limit for one party in a day (income tax disallowance).'
                       % (fmt_inr(self.amount), fmt_inr(param(self.env, 'cash_limit'))))
        if self.mode != 'cash' and not self.reference:
            pts.append('UTR or cheque number missing.')
        if self.kind == 'advance':
            limit = c.value * c.advance_limit_pct / 100.0
            after = c.advance_outstanding + self.amount
            if after > limit:
                pts.append('Advance outstanding would be %s against a limit of %s (%.0f%% of %s).'
                           % (fmt_inr(after), fmt_inr(limit), c.advance_limit_pct, fmt_inr(c.value)))
        else:
            if not self.bill_id:
                pts.append('Choose the passed bill this payment is against.')
            else:
                bal = self.bill_id.sudo().balance_due
                if self.amount > bal + 1:
                    pts.append('Payment %s is more than the bill balance %s.' % (fmt_inr(self.amount), fmt_inr(bal)))
        return pts

    def action_post(self, override=False):
        need(self.env, ['group_acc'], 'post advances and payments (Accounts only)')
        for r in self:
            if r.state != 'draft':
                continue
            pts = r._open_points()
            if pts and not override:
                raise UserError('%s cannot be posted:\n- %s\n\nA Director can override with a reason.' % (r.name, '\n- '.join(pts)))
            r.write({'state': 'posted', 'posted_by_id': self.env.user.id, 'overridden': bool(pts)})
            if r.bill_id:
                r.bill_id._update_paid()
        return True

    def action_override(self):
        self.ensure_one()
        return self.env['road.override.wizard'].open_for(self, 'post')

    def _apply_override(self, gate, reason):
        self.action_post(override=True)

    def action_cancel(self):
        need(self.env, ['group_acc_head'], 'cancel a posted advance or payment')
        bills = self.mapped('bill_id')
        self.write({'state': 'cancel'})
        bills._update_paid()
