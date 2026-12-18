from odoo import fields, models


class RoadWorkType(models.Model):
    _name = 'road.work.type'
    _description = 'Work type'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    code = fields.Char()
    uom = fields.Char('Unit', required=True, default='cum')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)


class RoadMachine(models.Model):
    _name = 'road.machine'
    _description = 'Machine or equipment'
    _order = 'code'
    _rec_names_search = ['code', 'name']

    name = fields.Char(required=True)
    code = fields.Char(required=True)
    machine_type = fields.Selection([
        ('excavator', 'Excavator'), ('backhoe', 'Backhoe loader (JCB)'),
        ('roller', 'Vibratory roller'), ('grader', 'Motor grader'),
        ('paver', 'Paver'), ('tipper', 'Tipper'), ('mixer', 'Concrete mixer'),
        ('dg', 'DG set'), ('hydra', 'Hydra crane'), ('compressor', 'Air compressor'),
    ], required=True, default='backhoe')
    ownership = fields.Selection([('own', 'Own'), ('hired', 'Hired')], required=True, default='own')
    owner_partner_id = fields.Many2one('res.partner', string='Hired from')
    fuel_norm = fields.Float('Diesel norm (litres per hour)', required=True, default=5.0)
    hire_rate_hour = fields.Float('Hire rate per hour')
    site_id = fields.Many2one('road.site', string='Working at')
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('UNIQUE(code)', 'Machine code must be unique.')

    def _compute_display_name(self):
        for m in self:
            m.display_name = '%s %s' % (m.code or '', m.name or '')
