import logging

from odoo.tools import config

_logger = logging.getLogger(__name__)

M = 'ochre_aaa_construction.'
PASSWORD = '1234'

# login, name, role group, department, job title, level
USERS = [
    ('ashok', 'Ashok Sharma', 'group_director', 'Management', 'Director', 'L2'),
    ('vikas', 'Vikas Gupta', 'group_acc_head', 'Accounts', 'Accounts Head', 'L3'),
    ('neha', 'Neha Kotwal', 'group_acc', 'Accounts', 'Accounts Executive', 'L4'),
    ('rakesh', 'Rakesh Manhas', 'group_pm', 'Projects', 'Project Head', 'L3'),
    ('sunil', 'Sunil Thakur', 'group_site', 'Projects', 'Site Engineer', 'L4'),
    ('imran', 'Imran Bhat', 'group_site', 'Projects', 'Site Engineer', 'L4'),
    ('rohit', 'Rohit Slathia', 'group_site', 'Projects', 'Site Engineer', 'L4'),
    ('ajay', 'Ajay Rana', 'group_site', 'Projects', 'Site Engineer', 'L4'),
    ('ashraf', 'Mohd Ashraf Wani', 'group_site', 'Projects', 'Site Engineer', 'L4'),
    ('deepak', 'Deepak Bhagat', 'group_site', 'Projects', 'Site Engineer', 'L4'),
    ('kuldeep', 'Kuldeep Singh Jamwal', 'group_store', 'Store', 'Store Keeper', 'L4'),
    ('anil', 'Anil Raina', 'group_support', 'Management', 'IT Support (view only)', ''),
]

MATERIALS = [
    # name, uom xmlid, rate
    ('Cement OPC 43 (50 kg bag)', 'uom.product_uom_unit', 385.0),
    ('Steel TMT Fe 500D', 'uom.product_uom_ton', 58500.0),
    ('Aggregate 40 mm', 'uom.product_uom_cubic_meter', 1450.0),
    ('Aggregate 20 mm', 'uom.product_uom_cubic_meter', 1550.0),
    ('GSB material', 'uom.product_uom_cubic_meter', 950.0),
    ('Coarse sand', 'uom.product_uom_cubic_meter', 1650.0),
    ('Bitumen VG-30', 'uom.product_uom_ton', 52000.0),
    ('Bitumen emulsion RS-1', 'uom.product_uom_ton', 48000.0),
    ('Shredded waste plastic', 'uom.product_uom_kgm', 32.0),
    ('Hume pipe NP3 600 mm', 'uom.product_uom_unit', 6800.0),
    ('Shuttering plates (set)', 'uom.product_uom_unit', 2500.0),
    ('Gabion boxes', 'uom.product_uom_unit', 1900.0),
]


def gstin(state_code, pan, entity='1'):
    chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    base = '%s%s%sZ' % (state_code, pan, entity)
    total = 0
    for i, ch in enumerate(base):
        v = chars.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return base + chars[(36 - total % 36) % 36]


def setup_company(env):
    company = env.company.sudo()
    india = env.ref('base.in')
    jk = env.ref('base.state_in_jk', raise_if_not_found=False)
    company.write({
        'name': 'AAA Construction and Builders',
        'street': 'Site office (address to confirm)',
        'city': 'Majalta, Udhampur',
        'zip': '182000',
        'state_id': jk.id if jk else False,
        'country_id': india.id,
        'email': 'info@example.com',
        'phone': '+91 00000 00000',
        'website': 'https://example.com',
        'vat': gstin('01', 'AAAFA0000A'),
        'currency_id': env.ref('base.INR').id,
    })
    env.ref('base.INR').sudo().active = True


def rename_admin(env):
    admin = env.ref('base.user_admin').sudo()
    if admin.login != 'ochre':
        admin.write({'login': 'ochre', 'name': 'Ochre Admin', 'password': PASSWORD})
    admin.partner_id.sudo().write({'email': 'ochre@example.com'})
    admin.notification_type = 'inbox'


def setup_users(env):
    """Create or refresh the customer users and employees. Returns {login: user}."""
    Users = env['res.users'].sudo().with_context(no_reset_password=True, mail_create_nolog=True)
    Dept = env['hr.department'].sudo()
    Emp = env['hr.employee'].sudo()
    all_groups = [env.ref(M + g) for g in ('group_site', 'group_pm', 'group_store', 'group_acc',
                                            'group_acc_head', 'group_support', 'group_director')]
    depts = {}
    out = {}
    for i, (login, name, grp, dept, job, _lvl) in enumerate(USERS):
        user = Users.with_context(active_test=False).search([('login', '=', login)], limit=1)
        cmds = [(3, g.id) for g in all_groups] + [(4, env.ref('base.group_user').id), (4, env.ref(M + grp).id)]
        vals = {'name': name, 'email': '%s@example.com' % login, 'notification_type': 'inbox',
                'active': True, 'group_ids': cmds}
        if user:
            user.write(vals)
        else:
            vals.update({'login': login, 'password': PASSWORD})
            user = Users.create(vals)
        user.partner_id.write({'phone': '+91 00000 %05d' % (i + 1), 'email': '%s@example.com' % login})
        out[login] = user
        if dept not in depts:
            d = Dept.search([('name', '=', dept)], limit=1) or Dept.create({'name': dept})
            depts[dept] = d
        emp = Emp.with_context(active_test=False).search([('user_id', '=', user.id)], limit=1)
        evals = {'name': name, 'department_id': depts[dept].id, 'job_title': job,
                 'work_email': '%s@example.com' % login, 'work_phone': '+91 00000 %05d' % (i + 1)}
        if emp:
            emp.write(evals)
        else:
            evals['user_id'] = user.id
            Emp.create(evals)
    # managers
    heads = {'Management': 'ashok', 'Accounts': 'vikas', 'Projects': 'rakesh', 'Store': 'rakesh'}
    for dname, login in heads.items():
        if dname in depts:
            mgr = Emp.search([('user_id', '=', out[login].id)], limit=1)
            depts[dname].manager_id = mgr
    return out


def setup_materials(env):
    Product = env['product.product'].sudo()
    categ = env['product.category'].sudo().search([('name', '=', 'Construction material')], limit=1)
    if not categ:
        categ = env['product.category'].sudo().create({'name': 'Construction material'})
    for name, uom, rate in MATERIALS:
        if Product.search_count([('name', '=', name)]):
            continue
        Product.create({'name': name, 'type': 'consu', 'uom_id': env.ref(uom).id, 'standard_price': rate,
                        'list_price': 0.0, 'categ_id': categ.id, 'purchase_ok': True, 'sale_ok': False})


def clean_mail(env):
    env['mail.mail'].sudo().search([]).unlink()


def post_init_hook(env):
    if config.get('test_enable'):
        _logger.info('ochre_aaa_construction: test run, standard setup only')
        setup_materials(env)
        return
    setup_company(env)
    rename_admin(env)
    users = setup_users(env)
    setup_materials(env)
    from .demo_loader import load
    try:
        with env.cr.savepoint():
            load(env, users)
            _logger.info('ochre_aaa_construction: demo data loaded')
    except Exception:
        _logger.exception('ochre_aaa_construction: demo load failed, module installed without demo data')
    clean_mail(env)
