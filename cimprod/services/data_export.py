"""Data export service — export shift registers and analytics to CSV/Excel."""

import csv
import json
from io import StringIO
from datetime import datetime, timedelta


def export_registers_csv(registers, env):
    """Export shift registers to CSV format."""
    output = StringIO()
    writer = csv.writer(output)

    # Header
    headers = [
        'Référence',
        'Date',
        'Ligne',
        'Poste',
        'Chef de Poste',
        'Équipe',
        'État',
        'Production (t)',
        'Arrêts (h)',
        'Disponibilité (%)',
        'Performance (%)',
        'Qualité (%)',
        'OEE (%)',
    ]
    writer.writerow(headers)

    # Data rows
    for reg in registers:
        operators = ', '.join(o.name for o in reg.operator_ids)
        writer.writerow([
            reg.name,
            reg.date.isoformat(),
            reg.line_id.name,
            reg.shift_id.name,
            reg.chef_poste_id.name,
            operators,
            dict(reg._fields['state'].selection)[reg.state],
            round(reg.total_production_t, 3),
            round(reg.total_downtime_h, 2),
            round(reg.availability * 100, 2),
            round(reg.performance * 100, 2),
            round(reg.quality * 100, 2),
            round(reg.oee * 100, 2),
        ])

    return output.getvalue()


def export_events_csv(registers, env):
    """Export equipment events to CSV format."""
    Event = env['cimprod.shift.event']

    output = StringIO()
    writer = csv.writer(output)

    # Header
    headers = [
        'Registre',
        'Date',
        'Équipement',
        'Type Événement',
        'Date Début',
        'Date Fin',
        'Durée (min)',
        'Raison Arrêt',
        'Commentaire',
    ]
    writer.writerow(headers)

    # Fetch all events
    events = Event.search([
        ('register_id', 'in', registers.ids),
    ], order='date_start desc')

    for evt in events:
        writer.writerow([
            evt.register_id.name,
            evt.register_id.date.isoformat(),
            evt.equipment_id.code,
            evt.event_type,
            evt.date_start.isoformat() if evt.date_start else '',
            evt.date_end.isoformat() if evt.date_end else '',
            evt.duration_minutes or '',
            evt.stop_reason_id.name if evt.stop_reason_id else '',
            evt.remark or '',
        ])

    return output.getvalue()


def export_production_csv(registers, env):
    """Export production data to CSV format."""
    Production = env['cimprod.shift.production']

    output = StringIO()
    writer = csv.writer(output)

    # Header
    headers = [
        'Registre',
        'Date',
        'Équipement',
        'Produit',
        'Silos',
        'Quantité Produite (t)',
        'Quantité Réalisée (t)',
        'Quantité Jour (t)',
        'Durée Marche (h)',
        'Durée Arrêt (h)',
        'Rendement (t/h)',
    ]
    writer.writerow(headers)

    # Fetch all productions
    prods = Production.search([
        ('register_id', 'in', registers.ids),
    ], order='register_id desc')

    for prod in prods:
        yield_rate = prod.quantity_produced_t / prod.running_hours if prod.running_hours > 0 else 0
        writer.writerow([
            prod.register_id.name,
            prod.register_id.date.isoformat(),
            prod.equipment_id.code,
            prod.product_id.name,
            prod.silo_id.name if prod.silo_id else '',
            round(prod.quantity_produced_t, 3),
            round(prod.realization_t, 3),
            round(prod.daily_quantity_t, 3),
            round(prod.running_hours, 2),
            round(prod.stop_hours, 2),
            round(yield_rate, 3),
        ])

    return output.getvalue()


def export_quality_csv(registers, env):
    """Export quality test results to CSV format."""
    QualityTest = env['cimprod.quality.test']

    output = StringIO()
    writer = csv.writer(output)

    # Header
    headers = [
        'Registre',
        'Date',
        'Équipement',
        'Type Test',
        'Valeur Mesurée',
        'Limite Inf.',
        'Limite Sup.',
        'Résultat',
        'Conformité (%)',
    ]
    writer.writerow(headers)

    # Fetch all tests
    tests = QualityTest.search([
        ('register_id', 'in', registers.ids),
    ], order='date desc')

    for test in tests:
        writer.writerow([
            test.register_id.name,
            test.register_id.date.isoformat(),
            test.equipment_id.code,
            dict(test._fields['test_type'].selection)[test.test_type],
            round(test.measured_value, 2) if test.measured_value else '',
            round(test.lower_spec, 2) if test.lower_spec else '',
            round(test.upper_spec, 2) if test.upper_spec else '',
            dict(test._fields['result'].selection)[test.result],
            round(test.conformity_percentage, 2) if test.conformity_percentage else '',
        ])

    return output.getvalue()


def get_analytics_summary(registers, env):
    """Compute analytics summary for a set of registers."""
    if not registers:
        return None

    total_production = sum(r.total_production_t for r in registers)
    total_downtime = sum(r.total_downtime_h for r in registers)
    avg_oee = sum(r.oee for r in registers) / len(registers) if registers else 0
    avg_availability = sum(r.availability for r in registers) / len(registers) if registers else 0
    avg_performance = sum(r.performance for r in registers) / len(registers) if registers else 0
    avg_quality = sum(r.quality for r in registers) / len(registers) if registers else 0

    # Count events by type
    Event = env['cimprod.shift.event']
    events = Event.search([('register_id', 'in', registers.ids)])

    event_counts = {}
    for evt in events:
        event_counts[evt.event_type] = event_counts.get(evt.event_type, 0) + 1

    return {
        'period': {
            'start_date': min(r.date for r in registers).isoformat(),
            'end_date': max(r.date for r in registers).isoformat(),
            'num_days': len(set(r.date for r in registers)),
            'num_shifts': len(registers),
        },
        'production': {
            'total_t': round(total_production, 3),
            'average_per_shift_t': round(total_production / len(registers), 3) if registers else 0,
        },
        'downtime': {
            'total_h': round(total_downtime, 2),
            'average_per_shift_h': round(total_downtime / len(registers), 2) if registers else 0,
            'percentage': round(100 * total_downtime / (24 * len(registers)), 2) if registers else 0,
        },
        'kpis': {
            'oee': round(avg_oee * 100, 2),
            'availability': round(avg_availability * 100, 2),
            'performance': round(avg_performance * 100, 2),
            'quality': round(avg_quality * 100, 2),
        },
        'events': event_counts,
    }
