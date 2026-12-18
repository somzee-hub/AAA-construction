from odoo import fields, models
from odoo.exceptions import UserError

PREFIX = 'ochre_aaa.'

DEFAULTS = {
    'contract_approval_limit': 5000000.0,
    'bill_approval_limit': 20000000.0,
    'advance_limit_pct': 10.0,
    'advance_recovery_pct': 25.0,
    'retention_pct': 5.0,
    'tds_pct': 1.0,
    'diesel_rate': 89.5,
    'diesel_tolerance_pct': 20.0,
    'labour_tolerance_pct': 5.0,
    'bill_variance_tolerance': 1000.0,
    'cash_limit': 10000.0,
}

MODULE = 'ochre_aaa_construction'


def param(env, key):
    raw = env['ir.config_parameter'].sudo().get_str(PREFIX + key, '')
    try:
        return float(raw) if raw not in (None, '') else DEFAULTS[key]
    except ValueError:
        return DEFAULTS[key]


def has(user, group):
    return user.has_group('%s.%s' % (MODULE, group))


def need(env, groups, action):
    """Raise unless the current user holds one of the module groups."""
    if env.su:
        return
    if not any(has(env.user, g) for g in groups):
        raise UserError("You are not allowed to %s." % action)


def fmt_inr(amount):
    amount = amount or 0.0
    sign = '-' if amount < 0 else ''
    amount = abs(amount)
    if amount >= 1e7:
        return '%s₹%.2f Cr' % (sign, amount / 1e7)
    if amount >= 1e5:
        return '%s₹%.2f L' % (sign, amount / 1e5)
    return '%s₹%s' % (sign, '{:,.0f}'.format(amount))


class RoadOverride(models.Model):
    _name = 'road.override'
    _description = 'Director override of a gate'
    _order = 'id desc'

    name = fields.Char('Document', required=True)
    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    gate = fields.Char(required=True)
    reason = fields.Text(required=True)
    user_id = fields.Many2one('res.users', string='Overridden by', default=lambda s: s.env.user)
    date = fields.Datetime(default=fields.Datetime.now)

    def action_open(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': self.res_model,
                'res_id': self.res_id, 'view_mode': 'form'}
