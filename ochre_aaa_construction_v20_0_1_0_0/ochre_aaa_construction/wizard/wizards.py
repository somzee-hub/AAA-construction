from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.common import need, has, param, PREFIX, DEFAULTS, MODULE


class RoadOverrideWizard(models.TransientModel):
    _name = 'road.override.wizard'
    _description = 'Director override'

    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    gate = fields.Char(required=True)
    document = fields.Char(readonly=True)
    open_points = fields.Text(readonly=True)
    reason = fields.Text(required=True)

    @api.model
    def open_for(self, record, gate):
        need(self.env, ['group_director'], 'override a gate (Director only)')
        pts = ''
        if hasattr(record, '_open_points'):
            pts = '\n'.join(record._open_points())
        elif record._name == 'road.site':
            pts = '\n'.join(record._start_open_points() if gate == 'start' else record._complete_open_points())
        elif record._name == 'road.bill':
            pts = record.check_notes
        wiz = self.create({'res_model': record._name, 'res_id': record.id, 'gate': gate,
                           'document': record.display_name, 'open_points': pts or 'No open points.', 'reason': '-'})
        wiz.reason = False
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': wiz.id,
                'view_mode': 'form', 'target': 'new', 'name': 'Director override'}

    def action_confirm(self):
        self.ensure_one()
        need(self.env, ['group_director'], 'override a gate (Director only)')
        if not (self.reason or '').strip() or len(self.reason.strip()) < 10:
            raise UserError('Write the reason for the override (at least 10 characters).')
        rec = self.env[self.res_model].browse(self.res_id)
        rec._apply_override(self.gate, self.reason)
        self.env['road.override'].sudo().create({
            'name': rec.display_name, 'res_model': self.res_model, 'res_id': self.res_id,
            'gate': self.gate, 'reason': self.reason, 'user_id': self.env.user.id,
        })
        if hasattr(rec, 'message_post'):
            rec.message_post(body='Director override (%s) by %s. Reason: %s' % (self.gate, self.env.user.name, self.reason))
        return {'type': 'ir.actions.act_window_close'}


class RoadSettings(models.TransientModel):
    _name = 'road.settings'
    _description = 'Road Works settings'

    contract_approval_limit = fields.Float('Project Head approves work orders up to')
    bill_approval_limit = fields.Float('Accounts Head passes bills up to')
    advance_limit_pct = fields.Float('Advance limit, % of work order')
    advance_recovery_pct = fields.Float('Advance recovered per bill, % of passed amount')
    retention_pct = fields.Float('Retention %')
    tds_pct = fields.Float('TDS on works contracts %')
    diesel_rate = fields.Float('Diesel rate per litre')
    diesel_tolerance_pct = fields.Float('Diesel above norm tolerance %')
    labour_tolerance_pct = fields.Float('Labour hours tolerance %')
    bill_variance_tolerance = fields.Float('Bill variance ignored up to (₹)')
    cash_limit = fields.Float('Cash payment limit per party per day (₹)')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        for k in DEFAULTS:
            if k in fields_list:
                res[k] = param(self.env, k)
        return res

    def action_save(self):
        need(self.env, ['group_director'], 'change settings')
        icp = self.env['ir.config_parameter'].sudo()
        for k in DEFAULTS:
            icp.set_str(PREFIX + k, str(self[k]))
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': 'Saved', 'message': 'Settings saved.', 'type': 'success',
                           'next': {'type': 'ir.actions.act_window_close'}}}


ROLES = [
    ('site', 'Site Engineer (own sites)'), ('pm', 'Project Head (all sites)'), ('store', 'Store Keeper'),
    ('acc', 'Accounts Executive'), ('acc_head', 'Accounts Head'), ('support', 'Support, view only'),
]
ROLE_GROUP = {'site': 'group_site', 'pm': 'group_pm', 'store': 'group_store', 'acc': 'group_acc',
              'acc_head': 'group_acc_head', 'support': 'group_support'}
ALL_GROUPS = ['group_site', 'group_pm', 'group_store', 'group_acc', 'group_acc_head', 'group_support', 'group_director']


class RoadAccessWizard(models.TransientModel):
    _name = 'road.access.wizard'
    _description = 'Give access'

    mode = fields.Selection([('existing', 'Existing user'), ('new', 'New user')], default='existing', required=True)
    user_id = fields.Many2one('res.users', domain=[('share', '=', False)])
    name = fields.Char()
    login = fields.Char()
    password = fields.Char('First password')
    role = fields.Selection(ROLES, default='site')
    site_ids = fields.Many2many('road.site', string='Sites as engineer')
    allowed = fields.Boolean('Access allowed', default=True)
    preview = fields.Text(compute='_compute_preview')

    @api.onchange('user_id')
    def _onchange_user(self):
        if self.user_id:
            u = self.user_id
            for key, grp in ROLE_GROUP.items():
                if u.has_group('%s.%s' % (MODULE, grp)):
                    self.role = key
            self.site_ids = self.env['road.site'].search([('engineer_id', '=', u.id)])
            self.allowed = u.active

    @api.depends('role', 'site_ids', 'allowed')
    def _compute_preview(self):
        S = self.env['road.site'].sudo()
        for w in self:
            if not w.allowed:
                w.preview = 'The user is blocked and cannot log in.'
                continue
            if w.role == 'site':
                n = len(w.site_ids)
                c = self.env['road.contract'].sudo().search_count([('site_id', 'in', w.site_ids.ids)])
                w.preview = ('Sees %d sites (%s), %d work orders on them, their measurement book, material, diesel and labour '
                             'logs, and bills to check. Sees no other site and no company totals.'
                             % (n, ', '.join(w.site_ids.mapped('code')) or 'none', c))
            elif w.role == 'pm':
                w.preview = 'Sees all %d sites. Raises and approves work orders up to the limit, starts and completes sites, checks bills.' % S.search_count([])
            elif w.role == 'store':
                w.preview = 'Issues material and diesel to every site. Reads sites and work orders.'
            elif w.role == 'acc':
                w.preview = 'Enters subcontractor bills, advances and payments. Reads every site log. Cannot pass bills.'
            elif w.role == 'acc_head':
                w.preview = 'Everything Accounts does, plus passes bills up to the limit and cancels entries.'
            else:
                w.preview = 'Reads every Road Works record and the Site Cost Desk. Cannot create, change or delete anything.'

    def action_apply(self):
        need(self.env, ['group_director'], 'give access (Director only)')
        self.ensure_one()
        Users = self.env['res.users'].sudo()
        if self.mode == 'new':
            if not (self.name and self.login and self.password):
                raise UserError('Enter name, login and first password.')
            if Users.with_context(active_test=False).search_count([('login', '=', self.login)]):
                raise UserError('Login %s is already taken.' % self.login)
            user = Users.create({'name': self.name, 'login': self.login, 'password': self.password,
                                 'email': '%s@example.com' % self.login, 'notification_type': 'inbox',
                                 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        else:
            user = self.user_id.sudo()
            if not user:
                raise UserError('Choose a user.')
        if user.id in (self.env.ref('base.user_admin').id, self.env.ref('base.user_root').id) or \
                user.has_group('%s.group_director' % MODULE):
            raise UserError('Directors and the Ochre admin cannot be changed here.')
        cmds = [(3, self.env.ref('%s.%s' % (MODULE, g)).id) for g in ALL_GROUPS]
        cmds.append((4, self.env.ref('%s.%s' % (MODULE, ROLE_GROUP[self.role])).id))
        user.write({'group_ids': cmds, 'active': self.allowed})
        Site = self.env['road.site'].sudo()
        if self.role == 'site':
            Site.search([('engineer_id', '=', user.id), ('id', 'not in', self.site_ids.ids)]).write({'engineer_id': False})
            self.site_ids.sudo().write({'engineer_id': user.id})
        self.env.transaction.invalidate_access_cache()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': 'Access updated', 'message': '%s is now %s.' % (user.name, dict(ROLES)[self.role]),
                           'type': 'success', 'next': {'type': 'ir.actions.act_window_close'}}}


class RoadDemoWizard(models.TransientModel):
    _name = 'road.demo.wizard'
    _description = 'Demo data'

    demo_loaded = fields.Boolean(compute='_compute_status')
    record_count = fields.Integer(compute='_compute_status')
    waiting = fields.Text('Waiting for the presenter', compute='_compute_status')

    def _compute_status(self):
        from ..demo_loader import is_loaded, waiting_list
        for w in self:
            w.demo_loaded = is_loaded(self.env)
            w.record_count = self.env['road.demo.record'].sudo().search_count([])
            w.waiting = waiting_list(self.env) if w.demo_loaded else ''

    def _reopen(self, msg):
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': 'Demo data', 'message': msg, 'type': 'success',
                           'next': {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'form',
                                    'target': 'new', 'name': 'Demo Data'}}}

    def action_load(self):
        need(self.env, ['group_director'], 'load demo data')
        from ..demo_loader import load
        from ..hooks import setup_users
        if self.env['road.site'].sudo().search_count([]):
            raise UserError('Sites already exist. Remove them, or use Reload.')
        users = setup_users(self.env)
        load(self.env, users)
        return self._reopen('Demo data loaded.')

    def action_reload(self):
        need(self.env, ['group_director'], 'reload demo data')
        from ..demo_loader import load, unload
        from ..hooks import setup_users
        unload(self.env)
        users = setup_users(self.env)
        load(self.env, users)
        return self._reopen('Demo data reloaded, dated from today.')

    def action_unload(self):
        need(self.env, ['group_director'], 'remove demo data')
        from ..demo_loader import unload
        unload(self.env)
        return self._reopen('Demo data removed.')
