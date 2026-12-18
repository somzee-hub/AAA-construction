from odoo import fields, models
from odoo.exceptions import UserError

from .common import need
from .site import SCHEMES


class RoadTender(models.Model):
    _name = 'road.tender'
    _description = 'Tender bid'
    _inherit = ['mail.thread']
    _order = 'bid_date desc, id desc'

    name = fields.Char('Work', required=True)
    nit_no = fields.Char('NIT / tender ID')
    package_no = fields.Char('Package no.')
    client_partner_id = fields.Many2one('res.partner', string='Department')
    scheme = fields.Selection(SCHEMES, default='pmgsy')
    work_kind = fields.Selection([('road', 'Road'), ('bridge', 'Bridge')], default='road')
    district = fields.Char()
    length_km = fields.Float('Length (km)')
    estimate = fields.Float('Department estimate', digits=(16, 2))
    bid_value = fields.Float('Our bid', digits=(16, 2))
    below_pct = fields.Float('Below estimate %', compute='_compute_below')
    bid_date = fields.Date('Bid submitted')
    status = fields.Selection([
        ('preparing', 'Preparing'), ('submitted', 'Submitted'), ('l1', 'L1, award awaited'),
        ('awarded', 'Awarded'), ('lost', 'Lost'), ('rejected', 'Technically rejected'),
    ], default='preparing', required=True, tracking=True)
    emd_amount = fields.Float('EMD / bid security', digits=(14, 2))
    site_id = fields.Many2one('road.site', readonly=True)
    note = fields.Text()

    def _compute_below(self):
        for t in self:
            t.below_pct = (t.estimate - t.bid_value) / t.estimate * 100.0 if t.estimate and t.bid_value else 0.0

    def action_award(self):
        need(self.env, ['group_pm'], 'record an award')
        for t in self:
            if t.site_id:
                raise UserError('A site already exists for this tender.')
            site = self.env['road.site'].create({
                'name': t.name, 'package_no': t.package_no, 'scheme': t.scheme, 'work_kind': t.work_kind,
                'client_partner_id': t.client_partner_id.id, 'district': t.district, 'length_km': t.length_km,
                'contract_value': t.bid_value, 'award_date': fields.Date.context_today(t),
            })
            t.write({'status': 'awarded', 'site_id': site.id})
        return {'type': 'ir.actions.act_window', 'res_model': 'road.site', 'res_id': self[:1].site_id.id, 'view_mode': 'form'}
