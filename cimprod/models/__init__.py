# Side-effect imports: each submodule registers its models with the Odoo ORM registry.
# pylint: disable=unused-import
from . import (
    # catalog / config (no cimprod FK deps)
    stop_reason,
    production_line,
    production_zone,
    production_equipment,
    silo,
    shift,
    shift_group,
    shift_group_member,
    # documents
    shift_register,
    shift_event,
    shift_production,
    shift_stock,
    consigne,
    # quality
    quality_test,
    # analytics
    kpi_snapshot,
    anomaly_score,
    # extends
    res_users,
    product_template,
)
