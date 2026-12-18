from odoo import api, fields, models


class RoadDemoRecord(models.Model):
    _name = 'road.demo.record'
    _description = 'Record created by the demo scenario'

    res_model = fields.Char(required=True, index=True)
    res_id = fields.Integer(required=True)


class RoadDemo(models.AbstractModel):
    _name = 'road.demo'
    _description = 'Demo entry points'

    @api.model
    def load_demo(self):
        from ..demo_loader import load
        from ..hooks import setup_users
        return load(self.env, setup_users(self.env))

    @api.model
    def remove_demo(self):
        from ..demo_loader import unload
        return unload(self.env)
