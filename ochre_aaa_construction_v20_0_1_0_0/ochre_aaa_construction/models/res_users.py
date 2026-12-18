from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_road_party = fields.Boolean('Subcontractor (party)')
    road_trade = fields.Char('Trade')


class ResUsers(models.Model):
    _inherit = 'res.users'

    road_role = fields.Char('Road Works role', compute='_compute_road_role', compute_sudo=True)

    def _compute_road_role(self):
        names = [('group_director', 'Director'), ('group_acc_head', 'Accounts Head'), ('group_pm', 'Project Head'),
                 ('group_acc', 'Accounts Executive'), ('group_site', 'Site Engineer'), ('group_store', 'Store Keeper'),
                 ('group_support', 'Support, view only')]
        groups = {k: self.env.ref('ochre_aaa_construction.' + k, raise_if_not_found=False) for k, _ in names}
        for u in self:
            role = ''
            for k, label in names:
                g = groups[k]
                if g and g in u.all_group_ids:
                    role = label
                    break
            u.road_role = role

    def action_road_change_access(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'road.access.wizard', 'view_mode': 'form', 'target': 'new',
                'context': {'default_mode': 'existing', 'default_user_id': self.id}}
