from . import models, controllers, wizards, report

def post_init_hook(cr, registry):
    from odoo import api, SUPERUSER_ID
    env = api.Environment(cr, SUPERUSER_ID, {})
    from .data.generate_demo_history import generate_history
    generate_history(env)
