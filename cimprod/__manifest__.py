{
    'name': 'CIMPROD — Cement Production Register',
    'version': '11.0.1.0.0',
    'summary': 'Digital shift register for a two-line cement plant (PFE)',
    'description': """
        Replaces the paper Registre de Poste with a tamper-evident,
        ALCOA+-compliant electronic logbook. Tracks machine events,
        computes OEE/MTBF/MTTR, exposes a real-time supervisory dashboard,
        and generates daily consolidated PDF reports.
    """,
    'author': 'Mohamed Benaissa',
    'category': 'Manufacturing',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',
        'mrp',
        'hr',
        'stock',
        'product',
    ],
    'data': [
        # Step 1 — security scaffold
        'security/cimprod_security.xml',
        'security/ir.model.access.csv',
        # Step 6 — seed data
        'data/cimprod_sequence.xml',
        'data/cimprod_stop_reason_data.xml',
        'data/cimprod_line_zone_equipment_data.xml',
        'data/cimprod_shift_data.xml',
        'data/cimprod_group_rotation_data.xml',
        'data/cimprod_mail_template.xml',
        'data/cimprod_cron_data.xml',
        # Step 7 — views
        'views/cimprod_menus.xml',
        'views/cimprod_dashboard_action.xml',
        'views/shift_register_views.xml',
        'views/shift_event_views.xml',
        'views/production_line_views.xml',
        'views/equipment_views.xml',
        'views/silo_views.xml',
        'views/group_views.xml',
        'views/consigne_views.xml',
        'views/kpi_views.xml',
        'views/anomaly_views.xml',
        'views/quality_test_views.xml',
        # Step 7 — wizard views
        'wizards/shift_close_wizard_views.xml',
        'wizards/cement_change_wizard_views.xml',
        # Step 8 — report
        'report/paperformat.xml',
        'report/daily_report_template.xml',
        'report/reports.xml',
    ],
    'qweb': [
        # 'static/src/xml/dashboard.xml',
        # 'static/src/xml/shift_register.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'post_init_hook': 'post_init_hook',
}
