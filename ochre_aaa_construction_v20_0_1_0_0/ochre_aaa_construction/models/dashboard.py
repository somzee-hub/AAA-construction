from datetime import timedelta

from odoo import api, fields, models

from .common import has, fmt_inr


class RoadDashboard(models.AbstractModel):
    _name = 'road.dashboard'
    _description = 'Site Cost Desk'

    def _can(self, model):
        return self.env[model].has_access('read')

    def _tile(self, label, value, model=None, domain=None, tone='', money=False, hint=''):
        return {'label': label, 'value': value, 'model': model, 'domain': domain or [], 'tone': tone,
                'money': money, 'hint': hint}

    @api.model
    def get_data(self):
        env = self.env
        user = env.user
        money = any(has(user, g) for g in ('group_pm', 'group_acc', 'group_support'))
        today = fields.Date.context_today(self)
        month_start = today.replace(day=1)
        rows = []

        sites = env['road.site'].search([('stage', '=', 'running')]) if self._can('road.site') else env['road.site']
        site_table = []
        if self._can('road.site'):
            over = sites.filtered('over_budget')
            billed = sum(sites.mapped('client_billed_amount'))
            cost = sum(sites.mapped('cost_total'))
            tiles = [
                self._tile('Running sites', str(len(sites)), 'road.site', [('stage', '=', 'running')]),
                self._tile('In mobilisation', str(env['road.site'].search_count([('stage', '=', 'mobilisation')])),
                           'road.site', [('stage', '=', 'mobilisation')]),
            ]
            if money:
                tiles += [
                    self._tile('Contract value running', fmt_inr(sum(sites.mapped('contract_value'))), 'road.site',
                               [('stage', '=', 'running')], money=True),
                    self._tile('Cost to date', fmt_inr(cost), 'road.site', [('stage', '=', 'running')], money=True),
                    self._tile('Margin to date', '%.1f%%' % ((billed - cost) / billed * 100.0) if billed else '0%',
                               'road.site', [('stage', '=', 'running')], money=True,
                               tone='bad' if billed and (billed - cost) / billed < 0.08 else 'good'),
                    self._tile('Sites above planned cost', str(len(over)), 'road.site', [('id', 'in', over.ids)],
                               tone='bad' if over else 'good'),
                ]
            rows.append({'title': 'Sites', 'tiles': tiles})
            for s in sites.sorted(lambda x: -x.cost_total):
                site_table.append({
                    'id': s.id, 'code': s.code, 'name': s.name, 'engineer': s.engineer_id.name or '',
                    'value': fmt_inr(s.contract_value) if money else '',
                    'billed': '%.0f%%' % s.progress_pct,
                    'material': fmt_inr(s.cost_material) if money else '',
                    'diesel': fmt_inr(s.cost_diesel + s.cost_hire) if money else '',
                    'sub': fmt_inr(s.cost_subcontract) if money else '',
                    'cost': fmt_inr(s.cost_total) if money else '',
                    'margin': ('%.1f%%' % s.margin_pct) if money and s.client_billed_amount else '',
                    'bad': s.over_budget, 'diesel_day': '%.0f L' % s.diesel_last_day,
                })

        if self._can('road.diesel.log'):
            D = env['road.diesel.log']
            last = D.search([], order='date desc', limit=1).date
            tiles = []
            if last:
                logs = D.search([('date', '=', last)])
                exc = D.search([('date', '>=', last - timedelta(days=6)), ('excess', '=', True)])
                tiles = [
                    self._tile('Diesel issued', '{:,.0f} L'.format(sum(logs.mapped('litres'))), 'road.diesel.log', [('date', '=', last)]),
                    self._tile('Machine hours', '{:,.0f}'.format(sum(logs.mapped('hours'))), 'road.diesel.log', [('date', '=', last)]),
                ]
                if money:
                    tiles.append(self._tile('Diesel and hire cost', fmt_inr(sum(logs.mapped('day_cost'))), 'road.diesel.log',
                                            [('date', '=', last)], money=True))
                tiles.append(self._tile('Above diesel norm, last 7 days', str(len(exc)), 'road.diesel.log',
                                        [('id', 'in', exc.ids)], tone='bad' if exc else 'good'))
                if self._can('road.labour.log'):
                    lab = env['road.labour.log'].search([('date', '=', last)])
                    tiles.append(self._tile('Labour man-hours', '{:,.0f}'.format(sum(lab.mapped('hours'))),
                                            'road.labour.log', [('date', '=', last)]))
            rows.append({'title': 'At site on %s' % (last.strftime('%d %b') if last else 'last day'), 'tiles': tiles})

        if self._can('road.bill'):
            B = env['road.bill']
            waiting_check = B.search([('state', '=', 'to_check')])
            waiting_pass = B.search([('state', '=', 'checked')])
            open_bills = waiting_check | waiting_pass
            above = open_bills.filtered('has_variance')
            month = B.search([('state', 'in', ('approved', 'paid')), ('approved_on', '>=', month_start)])
            tiles = [
                self._tile('Bills waiting site check', str(len(waiting_check)), 'road.bill', [('state', '=', 'to_check')]),
                self._tile('Bills waiting to be passed', str(len(waiting_pass)), 'road.bill', [('state', '=', 'checked')]),
                self._tile('Open bills above records', str(len(above)), 'road.bill', [('id', 'in', above.ids)],
                           tone='bad' if above else 'good',
                           hint=fmt_inr(sum(above.mapped('variance_amount'))) if money else ''),
            ]
            if money:
                tiles += [
                    self._tile('Passed this month', fmt_inr(sum(month.mapped('passed_gross'))), 'road.bill',
                               [('id', 'in', month.ids)], money=True),
                    self._tile('Held back this month', fmt_inr(sum(month.mapped('held_back'))), 'road.bill',
                               [('id', 'in', month.filtered(lambda b: b.held_back > 0).ids)], money=True, tone='good'),
                ]
            if self._can('road.override'):
                n = env['road.override'].search_count([])
                tiles.append(self._tile('Director overrides', str(n), 'road.override', [], tone='warn' if n else ''))
            rows.append({'title': 'Subcontractor bills', 'tiles': tiles})

        party_table = []
        if money and self._can('road.contract') and self._can('road.advance'):
            C = env['road.contract'].search([('state', '=', 'approved')])
            adv_out = sum(C.mapped('advance_outstanding'))
            old = C.filtered(lambda c: c.advance_age_days > 90 and c.advance_outstanding > 1)
            bal = sum(C.mapped('balance'))
            P = env['road.bill'].search([('state', 'in', ('approved', 'paid')), ('approved_on', '>=', month_start)])
            rec = sum(P.mapped('material_recovery')) + sum(P.mapped('diesel_recovery')) + sum(P.mapped('advance_recovery'))
            rows.append({'title': 'Money with parties', 'tiles': [
                self._tile('Advances outstanding', fmt_inr(adv_out), 'road.contract', [('id', 'in', C.filtered(lambda c: c.advance_outstanding > 1).ids)], money=True),
                self._tile('Advances older than 90 days', str(len(old)), 'road.contract', [('id', 'in', old.ids)],
                           tone='bad' if old else 'good', hint=fmt_inr(sum(old.mapped('advance_outstanding')))),
                self._tile('Due to parties on passed bills', fmt_inr(bal), 'road.bill', [('state', '=', 'approved')], money=True),
                self._tile('Recovered this month', fmt_inr(rec), 'road.bill', [('id', 'in', P.ids)], money=True,
                           hint='material, diesel, advance'),
                self._tile('Retention held', fmt_inr(sum(C.mapped('retention_held'))), 'road.contract', [('state', '=', 'approved')], money=True),
            ]})
            by_party = {}
            for c in C:
                p = by_party.setdefault(c.partner_id.id, {'id': c.partner_id.id, 'name': c.partner_id.name, 'sites': set(),
                                                          'adv': 0.0, 'mat': 0.0, 'billed': 0.0, 'passed': 0.0, 'held': 0.0, 'bal': 0.0})
                p['sites'].add(c.site_id.code)
                p['adv'] += c.advance_outstanding
                p['mat'] += c.material_chargeable + c.diesel_chargeable
                p['billed'] += c.billed_gross
                p['passed'] += c.passed_gross
                p['held'] += c.held_back
                p['passed_billed'] = p.get('passed_billed', 0.0) + c.passed_gross + c.held_back
                p['bal'] += c.balance
            for p in sorted(by_party.values(), key=lambda x: -(x['adv'] + x['bal'] + x['held'])):
                party_table.append({'id': p['id'], 'name': p['name'], 'sites': len(p['sites']),
                                    'adv': fmt_inr(p['adv']), 'mat': fmt_inr(p['mat']), 'billed': fmt_inr(p['billed']),
                                    'held': fmt_inr(p['held']), 'held_pct': '%.1f%%' % (p['held'] / p['passed_billed'] * 100.0) if p.get('passed_billed') else '',
                                    'bal': fmt_inr(p['bal']),
                                    'bad': bool(p.get('passed_billed') and p['held'] / p['passed_billed'] > 0.05)})

        if self._can('road.tender') and money:
            T = env['road.tender']
            live = T.search([('status', 'in', ('preparing', 'submitted', 'l1'))])
            won = T.search([('status', '=', 'awarded')])
            decided = T.search([('status', 'in', ('awarded', 'lost', 'rejected'))])
            rows.append({'title': 'Tenders', 'tiles': [
                self._tile('Bids live', str(len(live)), 'road.tender', [('id', 'in', live.ids)], hint=fmt_inr(sum(live.mapped('bid_value')))),
                self._tile('L1, award awaited', str(T.search_count([('status', '=', 'l1')])), 'road.tender', [('status', '=', 'l1')]),
                self._tile('Win rate', '%.0f%%' % (len(won) / len(decided) * 100.0) if decided else '0%', 'road.tender', [('id', 'in', decided.ids)]),
            ]})

        return {
            'user': user.name, 'money': money, 'rows': rows, 'sites': site_table[:25], 'parties': party_table[:12],
            'today': today.strftime('%d %b %Y'),
        }
