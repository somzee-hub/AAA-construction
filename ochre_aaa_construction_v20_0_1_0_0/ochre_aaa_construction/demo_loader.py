"""Demo scenario for AAA Construction and Builders.

Twenty-two sites in the Jammu division, fifteen parties, about sixty days of site logs,
two rounds of subcontractor RA bills moved through the real buttons, and records left
waiting for the presenter. Deterministic: no random numbers.
"""
import json
import logging
from datetime import timedelta

from odoo import fields

from .hooks import gstin
from .models.common import fmt_inr

_logger = logging.getLogger(__name__)

TRACKED = ['res.partner', 'road.tender', 'road.site', 'road.machine', 'road.contract', 'road.measurement',
           'road.material.issue', 'road.diesel.log', 'road.labour.log', 'road.advance', 'road.bill',
           'road.override', 'account.analytic.account', 'account.move']
WAITING_KEY = 'ochre_aaa.demo_waiting'
CR = 1e7

DEPTS = [
    ('d_udh', 'PMGSY Jammu, PIU Udhampur', 'Udhampur'),
    ('d_ram', 'PMGSY Jammu, PIU Ramban', 'Ramban'),
    ('d_doda', 'PMGSY Jammu, PIU Doda', 'Doda'),
    ('d_rnb', 'PW (R&B) Division Udhampur', 'Udhampur'),
    ('d_rnb_d', 'PW (R&B) Division Doda', 'Doda'),
    ('d_ksh', 'PMGSY Kashmir, PIU Anantnag', 'Anantnag'),
]

PARTIES = [
    ('patnitop', 'Patnitop Earthmovers', 'Earthwork', 'Kud'),
    ('tawi', 'Tawi Hill Constructions', 'Retaining and breast walls', 'Udhampur'),
    ('chenani', 'Chenani Road Works', 'GSB and WMM', 'Chenani'),
    ('birma', 'Birma Nallah Builders', 'Cross drainage and culverts', 'Udhampur'),
    ('ramstone', 'Ramban Stone Masonry Works', 'Breast walls', 'Ramban'),
    ('dodavalley', 'Doda Valley Contractors', 'Earthwork', 'Doda'),
    ('batote', 'Batote Infra Works', 'Bituminous works', 'Batote'),
    ('kud', 'Kud Hill Builders', 'Side drains and walls', 'Kud'),
    ('gool', 'Gool Retaining Walls Co.', 'Retaining walls', 'Ramban'),
    ('sudhar', 'Sudhar Labour Contractors', 'Labour supply on hire', 'Ramnagar'),
    ('ladhi', 'Ladhi Haulage and Tippers', 'Tippers on hire', 'Udhampur'),
    ('jhm', 'Jammu Hill Machines', 'Excavators on hire', 'Jammu'),
    ('udhbridge', 'Udhampur Bridge Works', 'Bridge works', 'Udhampur'),
    ('panchari', 'Panchari Crash Barrier Works', 'Crash barriers', 'Panchari'),
    ('kashmirinfra', 'Daksum Hill Infra', 'Earthwork and walls', 'Anantnag'),
]

# key, name, package, scheme, dept, district, block, km, value (Cr), kind, engineer, stage, margin target
SITES = [
    ('s1', 'Ramnagar to Dudu road, widening and upgradation', 'RNB/UDH/2025/112', 'rnb', 'd_rnb', 'Udhampur', 'Dudu', 24.0, 42.0, 'road', 'sunil', 'running', 0.13),
    ('s2', 'Karol Kumate to Notan (L122), waste plastic road', 'JK19-4295', 'pmgsy', 'd_ram', 'Ramban', '', 2.96, 3.1, 'road', 'imran', 'running', 0.06),
    ('s3', 'Span bridge on Bandhole to Parla Chapper road', 'JK14-536', 'pmgsy', 'd_udh', 'Udhampur', 'Dudu', 0.06, 4.2, 'bridge', 'sunil', 'running', 0.15),
    ('s4', 'Bhargran to Behota Part-I to Barkorte', 'JK04-4028', 'pmgsy', 'd_doda', 'Doda', '', 6.8, 7.9, 'road', False, 'mobilisation', 0.12),
    ('s5', 'Kukstay to Lalung link road', 'JK04-3871', 'pmgsy', 'd_doda', 'Doda', '', 5.4, 6.2, 'road', 'ajay', 'running', 0.14),
    ('s6', 'Maloti to Ondhi Thrown link road', 'JK19-3990', 'pmgsy', 'd_ram', 'Ramban', '', 4.1, 4.8, 'road', 'imran', 'running', 0.12),
    ('s7', 'Kalchanda to Khaloru link road', 'JK04-3925', 'pmgsy', 'd_doda', 'Doda', '', 6.2, 7.1, 'road', 'ajay', 'running', 0.15),
    ('s8', 'Pannasa Gandali to Blada link road', 'JK14-4110', 'pmgsy', 'd_udh', 'Udhampur', '', 3.8, 4.4, 'road', 'deepak', 'running', 0.13),
    ('s9', 'Majalta to Battal road, upgradation', 'RNB/UDH/2025/087', 'rnb', 'd_rnb', 'Udhampur', 'Majalta', 18.0, 28.0, 'road', 'sunil', 'running', 0.04),
    ('s10', 'Chenani to Sudhmahadev road, resurfacing', 'RNB/UDH/2025/094', 'rnb', 'd_rnb', 'Udhampur', 'Chenani', 21.0, 26.0, 'road', 'rohit', 'running', 0.14),
    ('s11', 'Panchari to Lander link road', 'JK14-4032', 'pmgsy', 'd_udh', 'Udhampur', 'Panchari', 7.5, 8.6, 'road', 'deepak', 'running', 0.16),
    ('s12', 'Gool to Sangaldan road, breast walls and drains', 'RNB/RMB/2025/041', 'rnb', 'd_rnb_d', 'Ramban', 'Gool', 12.0, 14.0, 'road', 'ashraf', 'running', 0.11),
    ('s13', 'Batote to Assar link road', 'JK19-4077', 'pmgsy', 'd_ram', 'Ramban', 'Batote', 9.2, 10.5, 'road', 'ashraf', 'running', 0.13),
    ('s14', 'Ramban to Gandhri link road', 'JK19-4120', 'pmgsy', 'd_ram', 'Ramban', '', 5.6, 6.4, 'road', 'imran', 'running', 0.14),
    ('s15', 'Kud to Patnitop road, crash barriers and drains', 'RNB/UDH/2025/131', 'rnb', 'd_rnb', 'Udhampur', 'Chenani', 8.0, 9.5, 'road', 'rohit', 'running', 0.12),
    ('s16', 'Thathri to Kahara road, widening', 'RNB/DOD/2025/058', 'rnb', 'd_rnb_d', 'Doda', 'Thathri', 15.0, 19.0, 'road', 'ajay', 'running', 0.11),
    ('s17', 'Dudu to Basantgarh link road', 'JK14-4155', 'pmgsy', 'd_udh', 'Udhampur', 'Dudu', 11.0, 12.8, 'road', 'deepak', 'running', 0.15),
    ('s18', 'Gandoh to Bhalla road, retaining walls', 'RNB/DOD/2025/066', 'rnb', 'd_rnb_d', 'Doda', 'Gandoh', 7.0, 11.0, 'road', 'ashraf', 'running', 0.12),
    ('s19', 'Ramnagar to Kaghote link road', 'JK14-4189', 'pmgsy', 'd_udh', 'Udhampur', 'Ramnagar', 4.9, 5.6, 'road', 'rohit', 'running', 0.14),
    ('s20', 'Kokernag to Daksum road, improvement', 'JK08-2214', 'pmgsy', 'd_ksh', 'Anantnag', 'Kokernag', 6.0, 8.2, 'road', 'ashraf', 'running', 0.13),
    ('s21', 'Ladhi to Jaganoo link road', 'JK14-3702', 'pmgsy', 'd_udh', 'Udhampur', 'Chenani', 3.2, 3.9, 'road', 'deepak', 'maintenance', 0.13),
    ('s22', 'Chenani to Kirmoo link road', 'JK14-3688', 'pmgsy', 'd_udh', 'Udhampur', 'Chenani', 4.4, 5.1, 'road', 'rohit', 'maintenance', 0.14),
]

# share of site value given to each kind of party, rate, work type xmlid suffix
RATES = {'ew': 185.0, 'bw': 2650.0, 'rw': 5400.0, 'cd': 95000.0, 'sd': 1150.0, 'gsb': 1350.0, 'wmm': 1600.0,
         'bt': 210.0, 'pw': 240.0, 'bs': 6800.0, 'bss': 9500.0, 'cb': 2900.0, 'lb': 62.0}
SHARE = {'ew': 0.18, 'bw': 0.15, 'rw': 0.14, 'cd': 0.06, 'sd': 0.04, 'gsb': 0.08, 'wmm': 0.06, 'bt': 0.10, 'pw': 0.12,
         'bs': 0.30, 'bss': 0.25, 'cb': 0.05, 'lb': 0.03}
DESC = {'ew': 'Earthwork in hill cutting and filling', 'bw': 'Breast wall, random rubble masonry in CM 1:6',
        'rw': 'Retaining wall, RCC M25', 'cd': 'Hume pipe culvert with head walls', 'sd': 'Lined side drain',
        'gsb': 'Laying and compacting GSB', 'wmm': 'Laying and compacting WMM', 'bt': 'Laying bituminous course (DBM and BC)',
        'pw': 'Laying plastic-waste modified bituminous course', 'bs': 'Bridge substructure, RCC', 'bss': 'Bridge superstructure, PSC girders',
        'cb': 'W-beam crash barrier, fixing', 'lb': 'Labour supply, man-hours'}

# contracts: site -> list of (party, [items], material basis, diesel basis)
WALL_CYCLE = ['tawi', 'ramstone', 'kud']


def _contract_plan():
    plan = {}
    wall_i = 0
    for key, name, pkg, scheme, dept, dist, block, km, val, kind, eng, stage, m in SITES:
        rows = []
        if kind == 'bridge':
            rows.append(('kud', ['rw'], 'company_recover', 'company_free'))
            plan[key] = rows
            continue
        if key == 's2':
            rows.append(('dodavalley', ['ew'], 'company_free', 'company_recover'))
            rows.append(('batote', ['pw'], 'company_free', 'company_free'))
            plan[key] = rows
            continue
        if key == 's20':
            rows.append(('kashmirinfra', ['ew', 'bw'], 'company_recover', 'company_recover'))
            plan[key] = rows
            continue
        ew_party = 'patnitop' if key in ('s1', 's9', 's16') else 'dodavalley'
        rows.append((ew_party, ['ew'], 'company_free', 'company_recover'))
        if key == 's12':
            rows.append(('gool', ['rw'], 'company_recover', 'company_free'))
            rows.append(('ramstone', ['bw'], 'company_recover', 'company_free'))
        else:
            wp = WALL_CYCLE[wall_i % 3]
            wall_i += 1
            rows.append((wp, ['bw', 'sd'] if wp == 'kud' else ['bw'], 'company_recover', 'company_free'))
        if scheme == 'pmgsy' and key not in ('s13',):
            rows.append(('birma', ['cd'], 'company_recover', 'company_free'))
        if key in ('s1', 's9', 's10', 's16'):
            rows.append(('chenani', ['gsb', 'wmm'], 'company_free', 'company_free'))
        if key in ('s10', 's15', 's17'):
            rows.append(('batote', ['bt'], 'company_free', 'company_free'))
        if key == 's15':
            rows.append(('panchari', ['cb'], 'company_recover', 'company_free'))
        if key in ('s1', 's9', 's10'):
            rows.append(('sudhar', ['lb'], 'company_free', 'company_free'))
        plan[key] = rows
    return plan


def is_loaded(env):
    return bool(env['road.demo.record'].sudo().search_count([]))


def waiting_list(env):
    raw = env['ir.config_parameter'].sudo().get_str(WAITING_KEY, '')
    try:
        return '\n'.join(json.loads(raw)) if raw else ''
    except ValueError:
        return ''


class Demo:
    def __init__(self, env, users):
        self.env = env(su=True)
        self.users = users
        self.T = fields.Date.context_today(self.env['road.site'])
        self.ctx = {'tracking_disable': True, 'mail_create_nolog': True, 'mail_notrack': True}
        self.waiting = []

    # ------------------------------------------------------------ helpers
    def U(self, login):
        return self.env(user=self.users[login].id, su=False, context=dict(self.env.context, **{'mail_notify_force_send': False}))

    def d(self, n):
        return self.T - timedelta(days=n)

    def ref(self, x):
        return self.env.ref('ochre_aaa_construction.' + x)

    # ------------------------------------------------------------ partners
    def partners(self):
        P = self.env['res.partner'].with_context(**self.ctx)
        india = self.env.ref('base.in')
        jk = self.env.ref('base.state_in_jk', raise_if_not_found=False)
        self.dept = {}
        for i, (k, name, town) in enumerate(DEPTS):
            self.dept[k] = P.create({'name': name, 'is_company': True, 'city': town, 'state_id': jk.id if jk else False,
                                     'country_id': india.id, 'email': 'dept%d@example.com' % (i + 1),
                                     'phone': '+91 00000 1%04d' % (i + 1), 'customer_rank': 1})
        self.party = {}
        for i, (k, name, trade, town) in enumerate(PARTIES):
            pan = 'AA%sF%s%04d%s' % ('BCDEFGHJKLMNPQRSTUV'[i], name[0].upper(), 1000 + i * 37, 'ABCDEFGHJKLMNPQ'[i])
            self.party[k] = P.create({
                'name': name, 'is_company': True, 'is_road_party': True, 'road_trade': trade, 'city': town,
                'state_id': jk.id if jk else False, 'country_id': india.id, 'supplier_rank': 1,
                'email': '%s@example.com' % k, 'phone': '+91 00000 2%04d' % (i + 1), 'vat': gstin('01', pan),
            })

    # ------------------------------------------------------------ tenders
    def tenders(self):
        T = self.env['road.tender'].with_context(**self.ctx)
        rows = [
            ('Ramban to Sanasar link road', 'JK19-4302', 'pmgsy', 'd_ram', 'Ramban', 7.4, 9.1, 8.3, 'submitted', 12),
            ('Bhalla to Bharat road, widening', 'RNB/DOD/2026/019', 'rnb', 'd_rnb_d', 'Doda', 14.0, 22.5, 0, 'preparing', 0),
            ('Tikri to Panchari road, upgradation', 'RNB/UDH/2026/044', 'rnb', 'd_rnb', 'Udhampur', 16.0, 24.0, 21.9, 'l1', 26),
            ('Span bridge over Tawi tributary at Chenani', 'JK14-4290', 'pmgsy', 'd_udh', 'Udhampur', 0.05, 5.4, 4.9, 'l1', 34),
            ('Mahore to Gulabgarh link road', 'JK11-3550', 'pmgsy', 'd_udh', 'Reasi', 6.0, 7.2, 6.9, 'lost', 75),
            ('Billawar to Machedi road, retaining walls', 'RNB/KTH/2026/007', 'rnb', 'd_rnb', 'Kathua', 9.0, 12.0, 11.1, 'rejected', 64),
            ('Pahalgam to Aru road, improvement', 'JK08-2301', 'pmgsy', 'd_ksh', 'Anantnag', 8.0, 11.5, 10.6, 'lost', 92),
            ('Assar to Kalhand link road', 'JK04-4011', 'pmgsy', 'd_doda', 'Doda', 5.2, 6.4, 5.9, 'lost', 120),
        ]
        for i, (name, pkg, scheme, dept, dist, km, est, bid, status, ago) in enumerate(rows):
            T.create({'name': name, 'package_no': pkg, 'nit_no': 'NIT-%02d/%s' % (i + 3, pkg.split('/')[0]), 'scheme': scheme,
                      'client_partner_id': self.dept[dept].id, 'district': dist, 'length_km': km, 'estimate': est * CR,
                      'bid_value': bid * CR, 'status': status, 'bid_date': self.d(ago) if ago else False,
                      'emd_amount': round(est * CR * 0.02, -3), 'work_kind': 'bridge' if km < 1 else 'road'})

    # ------------------------------------------------------------ sites
    def sites(self):
        S = self.env['road.site'].with_context(**self.ctx)
        self.site = {}
        self.meta = {}
        for i, (key, name, pkg, scheme, dept, dist, block, km, val, kind, eng, stage, m) in enumerate(SITES):
            started = self.d(150 + (i * 23) % 330) if stage != 'maintenance' else self.d(900 + i * 20)
            vals = {
                'name': name, 'package_no': pkg, 'scheme': scheme, 'client_partner_id': self.dept[dept].id,
                'district': dist, 'block': block, 'length_km': km, 'contract_value': val * CR, 'work_kind': kind,
                'engineer_id': self.users[eng].id if eng else False, 'planned_margin_pct': 12.0,
                'award_date': started - timedelta(days=45), 'start_date': started if stage != 'mobilisation' else self.d(-7),
                'completion_date': started + timedelta(days=540 if val > 15 else 365),
            }
            if stage == 'mobilisation':
                vals['award_date'] = self.d(118)
                vals['completion_date'] = self.d(-450)
            n = max(1, min(12, int(round(km / 2.0)))) if kind == 'road' else 1
            step = km / n
            vals['section_ids'] = [(0, 0, {'name': 'Stretch %d' % (j + 1), 'ch_from': round(j * step, 3),
                                           'ch_to': round((j + 1) * step, 3)}) for j in range(n)]
            s = S.create(vals)
            self.site[key] = s
            self.meta[key] = {'i': i, 'val': val, 'kind': kind, 'eng': eng, 'stage': stage, 'm': m}
            if stage in ('running', 'maintenance'):
                s.with_env(self.U('rakesh')).action_start()
            if stage == 'maintenance':
                s.with_env(self.U('rakesh')).action_complete()
                s.dlp_end_date = started + timedelta(days=365 + 5 * 365)
        # tenders that turned into sites
        T = self.env['road.tender'].with_context(**self.ctx)
        for key, ago in (('s4', 150), ('s1', 420), ('s9', 380)):
            s = self.site[key]
            T.create({'name': s.name, 'package_no': s.package_no, 'scheme': s.scheme, 'client_partner_id': s.client_partner_id.id,
                      'district': s.district, 'length_km': s.length_km, 'estimate': s.contract_value * 1.09,
                      'bid_value': s.contract_value, 'status': 'awarded', 'bid_date': self.d(ago), 'site_id': s.id,
                      'nit_no': 'NIT-%s' % s.package_no})

    # ------------------------------------------------------------ machines
    def machines(self):
        Mc = self.env['road.machine'].with_context(**self.ctx)
        self.mach = {}
        n = {'JCB': 0, 'EX': 0, 'RL': 0, 'TP': 0, 'DG': 0}

        def mk(prefix, name, mtype, own, norm, hire, site, owner=None):
            n[prefix] += 1
            return Mc.create({'code': '%s-%02d' % (prefix, n[prefix]), 'name': name, 'machine_type': mtype,
                              'ownership': own, 'fuel_norm': norm, 'hire_rate_hour': hire, 'site_id': site.id,
                              'owner_partner_id': owner.id if owner else False})
        for key, *_rest in SITES:
            meta = self.meta[key]
            if meta['stage'] != 'running':
                continue
            s = self.site[key]
            lst = []
            if meta['kind'] == 'bridge':
                lst.append(mk('DG', 'DG set 62.5 kVA', 'dg', 'own', 3.5, 0, s))
                lst.append(mk('JCB', 'Backhoe loader 3DX', 'backhoe', 'own', 5.0, 0, s))
                self.mach[key] = lst
                continue
            lst.append(mk('JCB', 'Backhoe loader 3DX', 'backhoe', 'own', 5.0, 0, s))
            lst.append(mk('EX', 'Excavator 20 t', 'excavator', 'hired', 14.0, 1750.0, s, self.party['jhm']))
            if meta['val'] >= 9 or key in ('s2',):
                lst.append(mk('RL', 'Vibratory roller 10 t', 'roller', 'own', 7.0, 0, s))
            if meta['val'] >= 14:
                lst.append(mk('TP', 'Tipper 10 wheel', 'tipper', 'hired', 4.5, 700.0, s, self.party['ladhi']))
            if key == 's1':
                lst.append(mk('DG', 'DG set 25 kVA, camp', 'dg', 'own', 2.5, 0, s))
            self.mach[key] = lst

    # ------------------------------------------------------------ contracts
    def contracts(self):
        self.con = {}          # site -> list of contracts
        self.lines = {}        # contract id -> {code: line}
        plan = _contract_plan()
        rakesh = self.U('rakesh')
        ashok = self.U('ashok')
        C = rakesh['road.contract'].with_context(**self.ctx)
        for key, rows in plan.items():
            meta = self.meta[key]
            if meta['stage'] == 'mobilisation':
                continue
            s = self.site[key]
            secs = s.section_ids
            out = []
            for j, (pk, codes, mb, db) in enumerate(rows):
                items = []
                for code in codes:
                    rate = RATES[code]
                    if pk == 'patnitop' and code == 'ew':
                        rate = 185.0
                    elif code == 'ew':
                        rate = 170.0 + (meta['i'] * 5) % 30
                    qty = round(meta['val'] * CR * SHARE[code] / rate, 0)
                    if code == 'cd':
                        qty = max(4, qty)
                    items.append((0, 0, {'work_type_id': self.ref('wt_' + code).id, 'name': DESC[code],
                                         'uom': self.ref('wt_' + code).uom, 'agreed_qty': qty, 'agreed_rate': rate}))
                date = self.d(66 - j) if pk != 'gool' else self.d(120)
                if meta['stage'] == 'maintenance':
                    date = s.start_date + timedelta(days=10 + j)
                c = C.create({
                    'site_id': s.id, 'partner_id': self.party[pk].id, 'section_id': secs[j % len(secs)].id,
                    'work_type_id': self.ref('wt_' + codes[0]).id, 'date': date, 'line_ids': items,
                    'material_basis': mb, 'diesel_basis': db,
                    'labour_rate_hour': RATES['lb'] if pk == 'sudhar' else 0.0,
                    'terms': 'Rates firm for the work order. Measurement jointly with the site engineer. '
                             'Advance recovered from running bills. Retention released after defect liability.',
                })
                c.action_submit()
                c.with_env(ashok).action_approve()
                c.write({'approved_on': date})
                if meta['stage'] == 'maintenance':
                    c.with_env(rakesh).action_close()
                out.append(c)
                self.lines[c.id] = {l.work_type_id.code.lower(): l for l in c.line_ids}
            self.con[key] = out
        # H5: bridge superstructure work order waiting the Director
        s3 = self.site['s3']
        c = C.create({
            'site_id': s3.id, 'partner_id': self.party['udhbridge'].id, 'section_id': s3.section_ids[:1].id,
            'work_type_id': self.ref('wt_bss').id, 'date': self.d(2), 'material_basis': 'company_free',
            'diesel_basis': 'company_free',
            'line_ids': [(0, 0, {'work_type_id': self.ref('wt_bss').id, 'name': DESC['bss'], 'uom': 'cum',
                                 'agreed_qty': 1900, 'agreed_rate': 9500.0})],
            'terms': 'PSC girders cast at site, launching by party. Staging material by party.',
        })
        c.action_submit()
        self.h5 = c
        c.activity_schedule('mail.mail_activity_data_todo', user_id=self.users['ashok'].id,
                            summary='Approve bridge superstructure work order %s' % c.name)

    def contract_of(self, key, party):
        for c in self.con.get(key, []):
            if c.partner_id == self.party[party]:
                return c
        return None

    # ------------------------------------------------------------ advances
    def advances(self):
        neha = self.U('neha')
        A = neha['road.advance'].with_context(**self.ctx)
        k = 0
        for key, cs in self.con.items():
            if self.meta[key]['stage'] != 'running':
                continue
            for c in cs:
                if c.partner_id == self.party['sudhar']:
                    continue
                pct = 0.06 + (k % 3) * 0.01
                k += 1
                date = c.date + timedelta(days=3)
                if c.partner_id == self.party['gool']:
                    date = self.d(112)
                    pct = 0.085
                a = A.create({'kind': 'advance', 'contract_id': c.id, 'date': date, 'amount': round(c.value * pct, -3),
                              'mode': 'rtgs' if c.value > 2e7 else 'neft', 'reference': 'UTR%010d' % (500000 + c.id * 97),
                              'purpose': 'Mobilisation advance'})
                a.action_post()
        # an earlier override: second advance to Tawi Hill at Majalta above the limit
        c = self.contract_of('s9', 'tawi') or self.con['s9'][1]
        a = A.create({'kind': 'advance', 'contract_id': c.id, 'date': self.d(40), 'amount': round(c.value * 0.07, -3),
                      'mode': 'rtgs', 'reference': 'UTR%010d' % 771234, 'purpose': 'Second crew for slide restoration'})
        wiz = self.U('ashok')['road.override.wizard'].browse(a.with_env(self.U('ashok')).action_override()['res_id'])
        wiz.reason = 'Party put a second crew on the slide at km 6 after the October rains. Recovery agreed at 40% per bill.'
        wiz.action_confirm()
        ov = self.env['road.override'].search([], order='id desc', limit=1)
        ov.date = fields.Datetime.to_datetime(self.d(40))

    # ------------------------------------------------------------ daily logs
    def logs(self):
        D = self.env['road.diesel.log'].with_context(road_skip_party_check=True, **self.ctx)
        L = self.env['road.labour.log'].with_context(**self.ctx)
        Ms = self.env['road.measurement'].with_context(**self.ctx)
        rate = 89.5
        diesel, labour, meas = [], [], []
        meter = {}
        for key, ms in self.mach.items():
            meta = self.meta[key]
            i = meta['i']
            s = self.site[key]
            ew = next((c for c in self.con[key] if c.work_type_id.code == 'EW'), None)
            walls = [c for c in self.con[key] if c.work_type_id.code in ('BW', 'RW') and c.partner_id != self.party['gool']]
            sudhar = self.contract_of(key, 'sudhar')
            for dd in range(60, 0, -1):
                day = self.d(dd)
                idle = (dd + i) % 7 == 0
                for m in ms:
                    if idle and m.machine_type != 'dg':
                        continue
                    hrs = 5 + ((dd * 3 + i + m.id) % 4) + (0.5 if (dd + m.id) % 3 == 0 else 0)
                    if m.machine_type == 'dg':
                        hrs = 6 + (dd % 3)
                    f = 0.92 + ((dd * 7 + i * 3 + m.id) % 20) / 100.0
                    if (dd * 5 + i + m.id) % 29 == 0:
                        f = 1.28
                    if key == 's2' and m.machine_type == 'excavator':
                        f = 1.32 + (dd % 3) / 100.0
                    op = meter.get(m.id, 1200.0 + m.id * 37 % 900)
                    cl = round(op + hrs, 1)
                    meter[m.id] = cl
                    vals = {'date': day, 'site_id': s.id, 'machine_id': m.id, 'meter_open': op, 'meter_close': cl,
                            'litres': round(hrs * m.fuel_norm * f, 0), 'rate': rate}
                    if m.machine_type == 'excavator' and ew:
                        vals.update({'partner_id': ew.partner_id.id, 'contract_id': ew.id,
                                     'chargeable': ew.diesel_basis == 'company_recover'})
                    if f >= 1.28:
                        vals['note'] = 'Operator to explain consumption'
                    diesel.append(vals)
                if idle:
                    continue
                labour.append({'date': day, 'site_id': s.id, 'category': 'unskilled', 'headcount': 6 + i % 5,
                               'hours': (6 + i % 5) * 8, 'rate_hour': 55.0})
                for c in walls:
                    hc = 10 + (i + c.id) % 6
                    labour.append({'date': day, 'site_id': s.id, 'partner_id': c.partner_id.id, 'contract_id': c.id,
                                   'category': 'mason', 'headcount': hc, 'hours': hc * 8})
                if sudhar:
                    hc = 22 + (dd + i) % 7
                    labour.append({'date': day, 'site_id': s.id, 'partner_id': sudhar.partner_id.id, 'contract_id': sudhar.id,
                                   'category': 'unskilled', 'headcount': hc, 'hours': hc * 8})
            # measurement book, weekly
            for c in self.con[key]:
                if c.partner_id in (self.party['gool'], self.party['sudhar']):
                    continue
                for code, line in self.lines[c.id].items():
                    for w, dd in enumerate((58, 51, 44, 37, 30, 23, 16, 9, 2)):
                        q = round(line.agreed_qty * (0.032 + ((w + i) % 3) * 0.004), 0 if line.uom != 'nos' else 0)
                        if line.uom == 'nos':
                            q = 1 if w % 3 == 1 else 0
                            if not q:
                                continue
                        ch = c.section_id.ch_from + (w * 0.2) % max(c.section_id.length_km, 0.2)
                        meas.append({'date': self.d(dd), 'site_id': s.id, 'contract_id': c.id, 'contract_line_id': line.id,
                                     'qty': q, 'ch_from': round(ch, 3), 'ch_to': round(ch + 0.2, 3),
                                     'recorded_by_id': self.users[meta['eng']].id})
        D.create(diesel)
        L.create(labour)
        Ms.create(meas)
        self.counts = {'diesel': len(diesel), 'labour': len(labour), 'measurement': len(meas)}

    # ------------------------------------------------------------ material
    def material(self):
        P = self.env['product.product']

        def prod(name):
            return P.search([('name', '=', name)], limit=1)
        cement, steel = prod('Cement OPC 43 (50 kg bag)'), prod('Steel TMT Fe 500D')
        agg20, sand, gsb = prod('Aggregate 20 mm'), prod('Coarse sand'), prod('GSB material')
        bit, plastic, pipe = prod('Bitumen VG-30'), prod('Shredded waste plastic'), prod('Hume pipe NP3 600 mm')
        kul = self.U('kuldeep')
        Mi = kul['road.material.issue'].with_context(**self.ctx)
        rows = []
        for key, cs in self.con.items():
            meta = self.meta[key]
            if meta['stage'] != 'running':
                continue
            i = meta['i']
            s = self.site[key]
            for w, dd in enumerate((57, 50, 43, 36, 29, 22, 15, 8, 3)):
                day = self.d(dd)
                rows.append({'date': day, 'site_id': s.id, 'product_id': cement.id, 'qty': 120 + (i * 7 + w * 11) % 90,
                             'rate': cement.standard_price, 'challan_no': 'CH-%d%03d' % (i + 1, w), 'vehicle_no': 'JK14A %04d' % (1100 + i * 13 + w)})
                if meta['kind'] == 'bridge':
                    rows.append({'date': day, 'site_id': s.id, 'product_id': steel.id, 'qty': 3 + w % 3,
                                 'rate': steel.standard_price, 'challan_no': 'CH-%d%03dS' % (i + 1, w)})
                for c in cs:
                    code = c.work_type_id.code
                    base = {'date': day, 'site_id': s.id, 'partner_id': c.partner_id.id, 'contract_id': c.id,
                            'challan_no': 'CH-%d%03d%s' % (i + 1, w, code), 'vehicle_no': 'JK14B %04d' % (2100 + c.id * 3 + w)}
                    if c.partner_id == self.party['gool']:
                        continue
                    if code in ('BW', 'RW'):
                        rows.append(dict(base, product_id=cement.id, qty=180 + (c.id + w * 7) % 80, rate=cement.standard_price))
                        if w % 2 == 0:
                            rows.append(dict(base, product_id=sand.id, qty=24 + w % 9, rate=sand.standard_price,
                                             challan_no=base['challan_no'] + 'S'))
                    elif code == 'GSB':
                        rows.append(dict(base, product_id=gsb.id, qty=260 + (c.id * 3 + w) % 60, rate=gsb.standard_price))
                    elif code in ('BT', 'PW') and w % 2 == 1:
                        rows.append(dict(base, product_id=bit.id, qty=5 + w % 3, rate=bit.standard_price))
                        if code == 'PW':
                            rows.append(dict(base, product_id=plastic.id, qty=650 + w * 20, rate=plastic.standard_price,
                                             challan_no=base['challan_no'] + 'P'))
                    elif code == 'CD' and w in (1, 4, 7):
                        rows.append(dict(base, product_id=pipe.id, qty=8, rate=pipe.standard_price))
        recs = Mi.create(rows)
        recs.action_issue()
        self.counts['material'] = len(rows)
        # H7: material for Birma Nallah Builders at Batote to Assar, where they hold no work order
        self.h7 = Mi.create({'date': self.d(0), 'site_id': self.site['s13'].id, 'partner_id': self.party['birma'].id,
                             'product_id': cement.id, 'qty': 150, 'rate': cement.standard_price, 'chargeable': True,
                             'challan_no': 'CH-1399', 'vehicle_no': 'JK14B 3301'})

    # ------------------------------------------------------------ bills
    def _bill(self, c, p_from, p_to, bill_date, factor=1.0, rate_up=0.0, labour_factor=1.0, no=''):
        neha = self.U('neha')
        B = neha['road.bill'].with_context(**self.ctx)
        lines = []
        for code, line in self.lines[c.id].items():
            if code == 'lb':
                continue
            ms = self.env['road.measurement'].search([('contract_line_id', '=', line.id),
                                                      ('date', '>=', p_from), ('date', '<=', p_to)])
            q = sum(ms.mapped('qty'))
            if not q:
                continue
            lines.append((0, 0, {'contract_line_id': line.id, 'billed_qty': round(q * factor, 0),
                                 'billed_rate': line.agreed_rate + rate_up}))
        vals = {'contract_id': c.id, 'party_bill_no': no, 'date': bill_date, 'period_from': p_from,
                'period_to': p_to, 'line_ids': lines}
        if c.partner_id == self.party['sudhar']:
            logs = self.env['road.labour.log'].search([('contract_id', '=', c.id), ('date', '>=', p_from), ('date', '<=', p_to)])
            vals.update({'labour_hours_billed': round(sum(logs.mapped('hours')) * labour_factor, 0),
                         'labour_rate_billed': c.labour_rate_hour})
        if not lines and not vals.get('labour_hours_billed'):
            return None
        return B.create(vals)

    def _move(self, b, to, checked_on=None, passed_on=None, paid_on=None, verified=False):
        """Move a bill through the real buttons as far as `to`."""
        eng = self.meta[next(k for k, s in self.site.items() if s == b.site_id)]['eng']
        b.action_submit()
        if to == 'to_check':
            return b
        b.with_env(self.U(eng)).action_check()
        if checked_on:
            b.message_ids[:1].sudo().write({'date': fields.Datetime.to_datetime(checked_on)})
        if to == 'checked':
            return b
        passer = 'ashok' if b.billed_amount > 2e7 else 'vikas'
        rb = b.with_env(self.U(passer))
        if verified or b.has_variance:
            rb.action_pass_verified()
        else:
            rb.action_approve()
        if passed_on:
            b.write({'approved_on': passed_on})
        if to == 'approved' or b.state == 'paid':
            return b
        A = self.U('neha')['road.advance'].with_context(**self.ctx)
        p = A.create({'kind': 'payment', 'contract_id': b.contract_id.id, 'bill_id': b.id, 'date': paid_on,
                      'amount': round(b.balance_due, 2), 'mode': 'rtgs' if b.balance_due > 2e5 else 'neft',
                      'reference': 'UTR%010d' % (900000 + b.id * 131)})
        p.action_post()
        return b

    def bills(self):
        p1 = (self.d(60), self.d(34))
        p2 = (self.d(33), self.d(6))
        k = 0
        self.h1 = self.h2 = self.kud_bill = None
        for key, cs in self.con.items():
            if self.meta[key]['stage'] != 'running':
                continue
            for c in cs:
                pk = next(x for x, p in self.party.items() if p == c.partner_id)
                if pk == 'gool':
                    continue
                pat = pk == 'patnitop'
                tawi9 = pk == 'tawi' and key == 's9'
                no1 = '%s/%d/1' % (pk[:3].upper(), c.id)
                b1 = self._bill(c, p1[0], p1[1], self.d(31), factor=1.10 if pat else 1.0,
                                rate_up=150.0 if tawi9 else 0.0, labour_factor=1.02, no=no1)
                if b1:
                    self._move(b1, 'paid', passed_on=self.d(25), paid_on=self.d(15))
                    b1.write({'approved_on': self.d(25)})
                no2 = '%s/%d/2' % (pk[:3].upper(), c.id)
                if key == 's1' and pat:
                    b2 = self._bill(c, p2[0], p2[1], self.d(5), factor=1.14, rate_up=25.0, no=no2)
                    self._move(b2, 'checked')
                    self.h1 = b2
                    continue
                if key == 's10' and pk == 'sudhar':
                    b2 = self._bill(c, p2[0], p2[1], self.d(5), labour_factor=1.21, no=no2)
                    self._move(b2, 'to_check')
                    self.h2 = b2
                    continue
                if pat and key == 's9':
                    b2 = self._bill(c, p2[0], p2[1], self.d(5), factor=1.09, no=no2)
                    self._move(b2, 'to_check')
                    continue
                factor = 1.08 if pat else 1.0
                b2 = self._bill(c, p2[0], p2[1], self.d(5), factor=factor, labour_factor=1.01, no=no2)
                if not b2:
                    continue
                stage = ['paid', 'approved', 'checked', 'to_check'][k % 4]
                if pk == 'kud' and not self.kud_bill:
                    stage = 'approved'
                if pat:
                    stage = 'paid'
                k += 1
                self._move(b2, stage, passed_on=self.d(3), paid_on=self.d(1))
                if pk == 'kud' and stage == 'approved' and not self.kud_bill:
                    self.kud_bill = b2
        # a few vendor bills in Accounting, to show the link
        try:
            done = self.env['road.bill'].search([('site_id', '=', self.site['s1'].id), ('state', '=', 'paid')], limit=3)
            for b in done:
                with self.env.cr.savepoint():
                    b.with_env(self.U('vikas')).action_create_vendor_bill()
        except Exception:
            _logger.exception('ochre_aaa_construction: vendor bills skipped')

    # ------------------------------------------------------------ heroes
    def heroes(self):
        neha = self.U('neha')
        A = neha['road.advance'].with_context(**self.ctx)
        bat = self.contract_of('s10', 'batote')
        bat.invalidate_recordset()
        room = bat.value * bat.advance_limit_pct / 100.0 - bat.advance_outstanding
        amount = (int(max(room, 0) / 100000) + 6) * 100000.0
        self.h3 = A.create({'kind': 'advance', 'contract_id': bat.id, 'date': self.d(0), 'amount': amount,
                            'mode': 'rtgs', 'reference': 'UTR%010d' % 880011,
                            'purpose': 'Second advance before winter shutdown'})
        self.h4 = None
        if self.kud_bill:
            self.h4 = A.create({'kind': 'payment', 'contract_id': self.kud_bill.contract_id.id, 'bill_id': self.kud_bill.id,
                                'date': self.d(0), 'amount': 45000.0, 'mode': 'cash', 'purpose': 'Cash asked for at site'})

    # ------------------------------------------------------------ opening and billing to department
    def opening(self):
        for key, meta in self.meta.items():
            s = self.site[key]
            if meta['stage'] == 'mobilisation':
                continue
            if meta['stage'] == 'maintenance':
                billed = s.contract_value * 0.985
                s.write({'client_billed_amount': round(billed, -3), 'opening_cost': round(billed * (1 - meta['m']), -3)})
                continue
            s.invalidate_recordset()
            new_cost = s.cost_total
            progress = 0.18 + (meta['i'] * 7 % 50) / 100.0
            billed = s.contract_value * progress
            need = new_cost / (1 - meta['m']) * 1.15
            if billed < need:
                billed = need
            opening = billed * (1 - meta['m']) - new_cost
            s.write({'client_billed_amount': round(billed, -3), 'opening_cost': round(max(opening, 0.0), -3)})

    def finish(self):
        # close stale to-dos, clear queued mail
        self.env['mail.mail'].sudo().search([]).unlink()
        s1, s4, s10 = self.site['s1'], self.site['s4'], self.site['s10']
        w = []
        if self.h1:
            w.append('1. vikas: open %s (Patnitop Earthmovers, %s). Pass Bill is refused: %s above records. '
                     'Pass at Verified Amount. Held back this month moves on the Site Cost Desk.'
                     % (self.h1.name, s1.code, fmt_inr(self.h1.variance_amount)))
        if self.h2:
            w.append(('2. rohit then vikas: %s (Sudhar Labour, %s). rohit checks at site; vikas sees {:,.0f} man-hours billed against {:,.0f} in the muster.'
                      % (self.h2.name, s10.code)).format(self.h2.labour_hours_billed, self.h2.labour_hours_recorded))
        w.append('3. vikas then ashok: advance %s to Batote Infra Works, %s. Post is refused (above 10%% of the work order). ashok overrides with a reason.' % (self.h3.name, fmt_inr(self.h3.amount)))
        if self.h4:
            w.append('4. neha: cash payment %s of ₹45,000 to Kud Hill Builders. Post is refused (cash limit).' % self.h4.name)
        w.append('5. rakesh then ashok: work order %s, Udhampur Bridge Works, %s. rakesh cannot approve his own; ashok approves.'
                 % (self.h5.name, fmt_inr(self.h5.value)))
        w.append('6. rakesh: site %s (Bhargran to Behota). Start Work is refused (no site engineer). Assign ajay, Start Work again.' % s4.code)
        w.append('7. kuldeep: material issue %s, cement to Birma Nallah Builders at %s. Issue is refused (no work order there).'
                 % (self.h7.name, self.site['s13'].code))
        w.append('8. imran: Diesel and Machine Log, filter Above diesel norm. The excavator at %s runs about 30%% above norm every day.' % self.site['s2'].code)
        self.waiting = w
        self.env['ir.config_parameter'].sudo().set_str(WAITING_KEY, json.dumps(w))

    def run(self):
        self.partners()
        self.tenders()
        self.sites()
        self.machines()
        self.contracts()
        self.advances()
        self.logs()
        self.material()
        self.bills()
        self.heroes()
        self.opening()
        self.finish()


def load(env, users):
    env = env(su=True)
    if is_loaded(env) or env['road.site'].search_count([]):
        return False
    before = {m: env[m].with_context(active_test=False).search([], order='id desc', limit=1).id or 0 for m in TRACKED}
    demo = Demo(env, users)
    demo.run()
    rows = []
    for m in TRACKED:
        new = env[m].with_context(active_test=False).search([('id', '>', before[m])])
        rows += [{'res_model': m, 'res_id': i} for i in new.ids]
    env['road.demo.record'].create(rows)
    _logger.info('ochre_aaa_construction: demo loaded, %d records tracked, logs %s', len(rows), demo.counts)
    return True


def unload(env):
    env = env(su=True)
    R = env['road.demo.record']

    def ids(model):
        return R.search([('res_model', '=', model)]).mapped('res_id')
    sites = env['road.site'].browse(ids('road.site')).exists()
    partners = env['res.partner'].browse(ids('res.partner')).exists()
    site_dom = [('site_id', 'in', sites.ids)]
    # vendor bills raised against demo parties
    moves = env['account.move'].search([('partner_id', 'in', partners.ids)]) | env['account.move'].browse(ids('account.move')).exists()
    for mv in moves:
        if mv.state == 'posted':
            mv.button_draft()
    moves.with_context(force_delete=True).unlink()
    targets = set()
    for model in ('road.advance', 'road.bill', 'road.measurement', 'road.material.issue', 'road.diesel.log', 'road.labour.log'):
        recs = env[model].search(site_dom) | env[model].browse(ids(model)).exists()
        if model in ('road.advance', 'road.bill'):
            recs |= env[model].search([('partner_id', 'in', partners.ids)])
        targets |= {(model, i) for i in recs.ids}
        recs.unlink()
    contracts = env['road.contract'].search(site_dom) | env['road.contract'].browse(ids('road.contract')).exists()
    targets |= {('road.contract', i) for i in contracts.ids} | {('road.site', i) for i in sites.ids}
    contracts.unlink()
    ovs = env['road.override'].search([]).filtered(lambda o: (o.res_model, o.res_id) in targets)
    (ovs | env['road.override'].browse(ids('road.override')).exists()).unlink()
    env['road.tender'].browse(ids('road.tender')).exists().unlink()
    env['road.tender'].search([('site_id', 'in', sites.ids)]).unlink()
    (env['road.machine'].with_context(active_test=False).search(site_dom)
     | env['road.machine'].browse(ids('road.machine')).exists()).unlink()
    analytic = env['account.analytic.account'].browse(ids('account.analytic.account')).exists() | sites.mapped('analytic_account_id')
    sites.unlink()
    for a in analytic.exists():
        try:
            with env.cr.savepoint():
                a.unlink()
        except Exception:
            a.active = False
    for p in partners.sorted(lambda p: not p.parent_id):
        try:
            with env.cr.savepoint():
                p.unlink()
        except Exception:
            p.active = False
    R.search([]).unlink()
    env['ir.config_parameter'].set_str(WAITING_KEY, '')
    env['mail.mail'].search([]).unlink()
    return True
