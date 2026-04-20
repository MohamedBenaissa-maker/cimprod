from odoo import http
import json
import logging
from datetime import datetime

_logger = logging.getLogger(__name__)


class CimprodDashboardController(http.Controller):
    """Server-Sent Events stream for the real-time dashboard."""

    @http.route(
        '/cimprod/api/dashboard/today',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def get_today_registers(self):
        """Fetch today's shift registers with KPI aggregates."""
        env = http.request.env
        today = datetime.now().date()

        registers = env['cimprod.shift.register'].search([
            ('date', '=', today.isoformat()),
        ], order='shift_id asc')

        data = [{
            'id': reg.id,
            'name': reg.name,
            'line_id': reg.line_id.id,
            'line_name': reg.line_id.name,
            'shift_id': reg.shift_id.id,
            'shift_name': reg.shift_id.name,
            'state': reg.state,
            'total_production_t': round(reg.total_production_t, 3),
            'total_downtime_h': round(reg.total_downtime_h, 2),
            'availability': round(reg.availability * 100, 2),
            'performance': round(reg.performance * 100, 2),
            'quality': round(reg.quality * 100, 2),
            'oee': round(reg.oee * 100, 2),
        } for reg in registers]

        return http.request.make_response(
            json.dumps(data),
            headers={'Content-Type': 'application/json'},
        )

    @http.route(
        '/cimprod/api/dashboard/equipment-status',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def get_equipment_status(self):
        """Fetch current equipment status."""
        env = http.request.env

        equipment = env['cimprod.production.equipment'].search([
            ('active', '=', True),
        ], order='line_id asc, code asc')

        def get_latest_event(equip):
            """Get the last event for this equipment."""
            latest = env['cimprod.shift.event'].search(
                [('equipment_id', '=', equip.id)],
                order='date_start desc',
                limit=1
            )
            if latest:
                return {
                    'type': latest.event_type,
                    'date': latest.date_start.isoformat() if latest.date_start else None,
                    'duration_minutes': latest.duration_minutes,
                }
            return None

        data = [{
            'id': equip.id,
            'code': equip.code,
            'name': equip.name,
            'line_id': equip.line_id.id,
            'zone_id': equip.zone_id.id,
            'zone_name': equip.zone_id.name,
            'status': 'active' if not get_latest_event(equip) or get_latest_event(equip)['type'] != 'stop' else 'stopped',
            'latest_event': get_latest_event(equip),
            'maintenance_interval_hours': equip.maintenance_interval_hours,
            'cumulative_hours': equip.cumulative_hours,
            'health_score': round(max(0, 100 * (1 - equip.cumulative_hours / max(equip.maintenance_interval_hours, 1))), 1),
        } for equip in equipment]

        return http.request.make_response(
            json.dumps(data),
            headers={'Content-Type': 'application/json'},
        )

    @http.route(
        '/cimprod/api/dashboard/silo-levels',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def get_silo_levels(self):
        """Fetch current silo stock levels."""
        env = http.request.env

        silos = env['cimprod.silo'].search([
            ('active', '=', True),
        ], order='zone_id asc, code asc')

        data = [{
            'id': silo.id,
            'code': silo.code,
            'name': silo.name,
            'zone_id': silo.zone_id.id,
            'zone_name': silo.zone_id.name,
            'capacity_t': round(silo.capacity_t, 3),
            'current_level_t': round(silo.current_level_t, 3),
            'fill_percentage': round(100 * silo.current_level_t / max(silo.capacity_t, 1), 1),
            'product_id': silo.product_id.id if silo.product_id else None,
            'product_name': silo.product_id.name if silo.product_id else None,
        } for silo in silos]

        return http.request.make_response(
            json.dumps(data),
            headers={'Content-Type': 'application/json'},
        )

    @http.route(
        '/cimprod/api/dashboard/kpi-summary',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def get_kpi_summary(self):
        """Fetch aggregated KPI metrics for today."""
        env = http.request.env
        today = datetime.now().date()

        registers = env['cimprod.shift.register'].search([
            ('date', '=', today.isoformat()),
        ])

        total_production = sum(r.total_production_t for r in registers)
        total_downtime = sum(r.total_downtime_h for r in registers)
        avg_oee = sum(r.oee for r in registers) / len(registers) if registers else 0
        avg_availability = sum(r.availability for r in registers) / len(registers) if registers else 0
        avg_performance = sum(r.performance for r in registers) / len(registers) if registers else 0
        avg_quality = sum(r.quality for r in registers) / len(registers) if registers else 0

        events = env['cimprod.shift.event'].search([
            ('register_id.date', '=', today.isoformat()),
            ('event_type', '=', 'stop'),
        ])
        num_stops = len(events)

        data = {
            'date': today.isoformat(),
            'num_shifts': len(registers),
            'total_production_t': round(total_production, 3),
            'total_downtime_h': round(total_downtime, 2),
            'num_stops': num_stops,
            'avg_oee': round(avg_oee * 100, 2),
            'avg_availability': round(avg_availability * 100, 2),
            'avg_performance': round(avg_performance * 100, 2),
            'avg_quality': round(avg_quality * 100, 2),
        }

        return http.request.make_response(
            json.dumps(data),
            headers={'Content-Type': 'application/json'},
        )

    @http.route(
        '/cimprod/api/dashboard/events',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def get_recent_events(self):
        """Fetch recent equipment events for the timeline."""
        env = http.request.env
        today = datetime.now().date()
        limit = 20

        events = env['cimprod.shift.event'].search([
            ('register_id.date', '=', today.isoformat()),
        ], order='date_start desc', limit=limit)

        data = [{
            'id': evt.id,
            'equipment_code': evt.equipment_id.code,
            'equipment_name': evt.equipment_id.name,
            'event_type': evt.event_type,
            'date_start': evt.date_start.isoformat() if evt.date_start else None,
            'date_end': evt.date_end.isoformat() if evt.date_end else None,
            'duration_minutes': evt.duration_minutes,
            'stop_reason': evt.stop_reason_id.name if evt.stop_reason_id else None,
            'remark': evt.remark,
        } for evt in events]

        return http.request.make_response(
            json.dumps(data),
            headers={'Content-Type': 'application/json'},
        )

    @http.route(
        '/cimprod/api/export/registers',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def export_registers(self):
        """Export shift registers to CSV."""
        from odoo.addons.cimprod.services import data_export as de
        env = http.request.env

        start_date = http.request.args.get('start_date')
        end_date = http.request.args.get('end_date')

        domain = []
        if start_date:
            domain.append(('date', '>=', start_date))
        if end_date:
            domain.append(('date', '<=', end_date))

        registers = env['cimprod.shift.register'].search(domain, order='date desc')
        csv_data = de.export_registers_csv(registers, env)

        filename = f'shift_registers_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        return http.request.make_response(
            csv_data,
            headers={
                'Content-Type': 'text/csv',
                'Content-Disposition': f'attachment; filename={filename}',
            },
        )

    @http.route(
        '/cimprod/api/export/analytics',
        type='http',
        auth='user',
        methods=['GET'],
        csrf=False,
    )
    def export_analytics(self):
        """Get analytics summary as JSON."""
        from odoo.addons.cimprod.services import data_export as de
        env = http.request.env

        start_date = http.request.args.get('start_date')
        end_date = http.request.args.get('end_date')

        domain = []
        if start_date:
            domain.append(('date', '>=', start_date))
        if end_date:
            domain.append(('date', '<=', end_date))

        registers = env['cimprod.shift.register'].search(domain)
        summary = de.get_analytics_summary(registers, env)

        return http.request.make_response(
            json.dumps(summary),
            headers={'Content-Type': 'application/json'},
        )
