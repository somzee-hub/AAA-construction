from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .common import need, has

SCHEMES = [
    ('pmgsy', 'PMGSY'), ('rnb', 'PW (R&B)'), ('pwd', 'PWD'),
    ('nhidcl', 'NHIDCL / BRO'), ('other', 'Other'),
]
STAGES = [
    ('mobilisation', 'Mobilisation'), ('running', 'Running'),
    ('maintenance', 'Defect liability'), ('closed', 'Closed'),
]


class RoadSite(models.Model):
    _name = 'road.site'
    _description = 'Site (awarded work)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'code'
    _rec_names_search = ['code', 'name', 'package_no']

    code = fields.Char(required=True, copy=False, default='New', readonly=True)
    name = fields.Char('Work', required=True, tracking=True)
    package_no = fields.Char('Package / agreement no.')
    scheme = fields.Selection(SCHEMES, required=True, default='pmgsy')
    work_kind = fields.Selection([('road', 'Road'), ('bridge', 'Bridge')], required=True, default='road')
    client_partner_id = fields.Many2one('res.partner', string='Department')
    district = fields.Char()
    block = fields.Char()
    length_km = fields.Float('Length (km)', digits=(10, 2))
    contract_value = fields.Monetary('Contract value', currency_field='currency_id', tracking=True)
    planned_margin_pct = fields.Float('Planned margin %', default=12.0)
    award_date = fields.Date()
    start_date = fields.Date()
    completion_date = fields.Date('Stipulated completion')
    dlp_end_date = fields.Date('Defect liability ends')
    engineer_id = fields.Many2one('res.users', string='Site engineer', tracking=True, index=True)
    stage = fields.Selection(STAGES, required=True, default='mobilisation', tracking=True)
    section_ids = fields.One2many('road.site.section', 'site_id', string='Stretches')
    contract_ids = fields.One2many('road.contract', 'site_id', string='Work orders')
    analytic_account_id = fields.Many2one('account.analytic.account', string='Analytic account', copy=False)
    client_billed_amount = fields.Monetary('Billed to department to date', currency_field='currency_id', tracking=True)
    opening_cost = fields.Monetary('Cost brought forward', currency_field='currency_id',
                                   help='Cost of the site up to go-live, taken from the old books (Busy).')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)
    note = fields.Text()

    cost_material = fields.Monetary(compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    cost_diesel = fields.Monetary(compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    cost_hire = fields.Monetary('Cost machine hire', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    cost_labour = fields.Monetary('Cost own labour', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    cost_subcontract = fields.Monetary(compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    cost_recovered = fields.Monetary('Recovered from parties', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    cost_total = fields.Monetary('Cost to date', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    margin_amount = fields.Monetary('Margin to date', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    margin_pct = fields.Float('Margin %', compute='_compute_costs', compute_sudo=True)
    progress_pct = fields.Float('Billed %', compute='_compute_costs', compute_sudo=True)
    budget_to_date = fields.Monetary('Planned cost to date', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    over_budget = fields.Boolean(compute='_compute_costs', compute_sudo=True)
    advance_outstanding = fields.Monetary('Advances outstanding', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    diesel_last_day = fields.Float('Diesel litres, last day', compute='_compute_costs', compute_sudo=True)
    diesel_cost_last_day = fields.Monetary('Diesel cost, last day', compute='_compute_costs', currency_field='currency_id', compute_sudo=True)
    machine_hours_last_day = fields.Float('Machine hours, last day', compute='_compute_costs', compute_sudo=True)
    contract_count = fields.Integer(compute='_compute_counts', compute_sudo=True)
    bill_count = fields.Integer(compute='_compute_counts', compute_sudo=True)
    party_count = fields.Integer('Parties', compute='_compute_counts', compute_sudo=True)

    _code_unique = models.Constraint('UNIQUE(code)', 'Site code must be unique.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('code', 'New') == 'New':
                vals['code'] = self.env['ir.sequence'].sudo().next_by_code('road.site') or 'New'
        return super().create(vals_list)

    def _compute_display_name(self):
        for s in self:
            s.display_name = '%s %s' % (s.code or '', s.name or '')

    @staticmethod
    def _sum(env, model, domain, field, group='site_id'):
        out = {}
        for site, total in env[model]._read_group(domain, [group], ['%s:sum' % field]):
            out[site.id] = total or 0.0
        return out

    def _compute_costs(self):
        env = self.env
        ids = self.ids
        dom = [('site_id', 'in', ids)]
        mat = self._sum(env, 'road.material.issue', dom + [('state', '=', 'issued')], 'amount')
        dsl = self._sum(env, 'road.diesel.log', dom, 'amount')
        hire = self._sum(env, 'road.diesel.log', dom, 'hire_amount')
        lab = self._sum(env, 'road.labour.log', dom + [('partner_id', '=', False)], 'amount')
        passed = [('state', 'in', ('approved', 'paid'))]
        sub = self._sum(env, 'road.bill', dom + passed, 'passed_gross')
        rec_m = self._sum(env, 'road.bill', dom + passed, 'material_recovery')
        rec_d = self._sum(env, 'road.bill', dom + passed, 'diesel_recovery')
        adv = self._sum(env, 'road.advance', dom + [('state', '=', 'posted'), ('kind', '=', 'advance')], 'amount')
        adv_rec = self._sum(env, 'road.bill', dom + passed, 'advance_recovery')
        last = {}
        for site, day in env['road.diesel.log']._read_group(dom, ['site_id'], ['date:max']):
            last[site.id] = day
        for s in self:
            sid = s.id
            s.cost_material = mat.get(sid, 0.0)
            s.cost_diesel = dsl.get(sid, 0.0)
            s.cost_hire = hire.get(sid, 0.0)
            s.cost_labour = lab.get(sid, 0.0)
            s.cost_subcontract = sub.get(sid, 0.0)
            s.cost_recovered = rec_m.get(sid, 0.0) + rec_d.get(sid, 0.0)
            s.cost_total = ((s.opening_cost or 0.0) + s.cost_material + s.cost_diesel + s.cost_hire + s.cost_labour
                            + s.cost_subcontract - s.cost_recovered)
            s.margin_amount = (s.client_billed_amount or 0.0) - s.cost_total
            s.margin_pct = (s.margin_amount / s.client_billed_amount * 100.0) if s.client_billed_amount else 0.0
            s.progress_pct = (s.client_billed_amount / s.contract_value * 100.0) if s.contract_value else 0.0
            planned_cost = (s.contract_value or 0.0) * (1 - (s.planned_margin_pct or 0.0) / 100.0)
            s.budget_to_date = planned_cost * s.progress_pct / 100.0
            s.over_budget = bool(s.budget_to_date and s.cost_total > s.budget_to_date * 1.05)
            s.advance_outstanding = adv.get(sid, 0.0) - adv_rec.get(sid, 0.0)
            day = last.get(sid)
            if day and isinstance(sid, int):
                logs = env['road.diesel.log'].search([('site_id', '=', sid), ('date', '=', day)])
                s.diesel_last_day = sum(logs.mapped('litres'))
                s.diesel_cost_last_day = sum(logs.mapped('amount')) + sum(logs.mapped('hire_amount'))
                s.machine_hours_last_day = sum(logs.mapped('hours'))
            else:
                s.diesel_last_day = s.diesel_cost_last_day = s.machine_hours_last_day = 0.0

    def _compute_counts(self):
        for s in self:
            s.contract_count = len(s.contract_ids)
            s.party_count = len(s.contract_ids.mapped('partner_id'))
            s.bill_count = self.env['road.bill'].search_count([('site_id', '=', s.id)]) if isinstance(s.id, int) else 0

    # ------------------------------------------------------------------ gates
    def _ensure_analytic(self):
        for s in self.sudo():
            if s.analytic_account_id:
                continue
            plan = s.env['account.analytic.plan'].search([('name', '=', 'Sites')], limit=1)
            if not plan:
                plan = s.env['account.analytic.plan'].create({'name': 'Sites'})
            s.analytic_account_id = s.env['account.analytic.account'].create({
                'name': '%s %s' % (s.code, s.name), 'code': s.code, 'plan_id': plan.id,
            })

    def _start_open_points(self):
        self.ensure_one()
        pts = []
        if not self.engineer_id:
            pts.append('No site engineer assigned.')
        if not self.contract_value:
            pts.append('Contract value not entered.')
        if not self.section_ids:
            pts.append('No stretches (chainage) defined.')
        if not self.start_date:
            pts.append('Start date not entered.')
        return pts

    def action_start(self, override=False):
        need(self.env, ['group_pm'], 'start work on a site')
        for s in self:
            if s.stage != 'mobilisation':
                raise UserError('Only a site in mobilisation can be started.')
            pts = s._start_open_points()
            if pts and not override:
                raise UserError('Site %s cannot move to Running:\n- %s' % (s.code, '\n- '.join(pts)))
            s._ensure_analytic()
            s.stage = 'running'
            s.message_post(body='Work started. Site moved to Running.')
        return True

    def _complete_open_points(self):
        self.ensure_one()
        pts = []
        open_bills = self.env['road.bill'].sudo().search([('site_id', '=', self.id), ('state', 'in', ('draft', 'to_check', 'checked'))])
        if open_bills:
            pts.append('%d subcontractor bills not yet passed: %s' % (len(open_bills), ', '.join(open_bills.mapped('name'))))
        unpaid = self.env['road.bill'].sudo().search([('site_id', '=', self.id), ('state', '=', 'approved')])
        if unpaid:
            pts.append('%d passed bills not fully paid.' % len(unpaid))
        if self.advance_outstanding > 1:
            pts.append('Advances not recovered: ₹{:,.0f}.'.format(self.advance_outstanding))
        return pts

    def action_complete(self, override=False):
        need(self.env, ['group_pm'], 'complete a site')
        for s in self:
            if s.stage != 'running':
                raise UserError('Only a running site can be completed.')
            pts = s._complete_open_points()
            if pts and not override:
                raise UserError('Site %s cannot be completed:\n- %s\n\nA Director can override with a reason.' % (s.code, '\n- '.join(pts)))
            s.stage = 'maintenance'
            if not s.dlp_end_date:
                s.dlp_end_date = fields.Date.context_today(s) + timedelta(days=5 * 365)
            s.message_post(body='Work completed. Site in defect liability period.')
        return True

    def action_close(self):
        need(self.env, ['group_director'], 'close a site')
        self.write({'stage': 'closed'})

    def action_override(self):
        self.ensure_one()
        gate = 'start' if self.stage == 'mobilisation' else 'complete'
        return self.env['road.override.wizard'].open_for(self, gate)

    def _apply_override(self, gate, reason):
        if gate == 'start':
            self.action_start(override=True)
        else:
            self.action_complete(override=True)

    # ------------------------------------------------------------- shortcuts
    def _open(self, model, name, extra=None):
        self.ensure_one()
        ctx = {'default_site_id': self.id}
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model,
                'view_mode': 'list,form', 'domain': [('site_id', '=', self.id)] + (extra or []), 'context': ctx}

    def action_view_contracts(self):
        return self._open('road.contract', 'Work orders')

    def action_view_bills(self):
        return self._open('road.bill', 'Subcontractor bills')

    def action_view_diesel(self):
        return self._open('road.diesel.log', 'Diesel and machine log')

    def action_view_material(self):
        return self._open('road.material.issue', 'Material issued')

    def action_view_labour(self):
        return self._open('road.labour.log', 'Labour muster')

    def action_view_advances(self):
        return self._open('road.advance', 'Advances and payments')


class RoadSiteSection(models.Model):
    _name = 'road.site.section'
    _description = 'Stretch of a site by chainage'
    _order = 'site_id, ch_from'

    site_id = fields.Many2one('road.site', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    ch_from = fields.Float('From km', digits=(10, 3))
    ch_to = fields.Float('To km', digits=(10, 3))
    length_km = fields.Float(compute='_compute_length', store=True, digits=(10, 3))

    @api.depends('ch_from', 'ch_to')
    def _compute_length(self):
        for r in self:
            r.length_km = max((r.ch_to or 0.0) - (r.ch_from or 0.0), 0.0)

    def _compute_display_name(self):
        for r in self:
            r.display_name = '%s (km %.3f to %.3f)' % (r.name or '', r.ch_from or 0, r.ch_to or 0)
