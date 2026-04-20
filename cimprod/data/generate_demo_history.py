# -*- coding: utf-8 -*-
import json
import random
from datetime import date, datetime, timedelta
from odoo import api, SUPERUSER_ID
from odoo.addons.cimprod.services import rotation_engine as re

def generate_history(env):
    """Generate 30 days of shift history and 90 days of KPI snapshots."""
    # 1. Basic check to prevent duplicate generation
    if env['cimprod.shift.register'].search_count([]) > 0:
        return

    print("CIMPROD: Generating demo history...")
    
    lines = env['cimprod.production.line'].search([])
    shifts = env['cimprod.shift'].search([], order='id')
    equipments = env['cimprod.production.equipment'].search([])
    stop_reasons = env['cimprod.stop.reason'].search([])
    products = env['product.product'].search([('default_code', 'in', ['CPJ42.5', 'CPJ32.5', 'CRP45', 'CLINK', 'RAWMEAL'])])
    
    if not lines or not shifts or not equipments:
        print("CIMPROD: Error - Missing base data (lines/shifts/equipments)")
        return

    # Map product to silo
    silos = env['cimprod.silo'].search([])
    product_to_silo = {s.product_id.id: s.id for s in silos}

    today = date.today()
    
    # 2. Generate 90 days of KPI snapshots for the trend line
    print("CIMPROD: Generating 90 days of KPI snapshots...")
    for i in range(90, 0, -1):
        snapshot_date = today - timedelta(days=i)
        for equip in equipments:
            # Base values with some variance
            base_oee = 0.75 + random.uniform(-0.1, 0.15)
            avail = 0.85 + random.uniform(-0.1, 0.1)
            perf = 0.90 + random.uniform(-0.05, 0.05)
            qual = 0.98 + random.uniform(-0.02, 0.02)
            
            # Unplanned downtime logic
            unplanned_h = 0.0
            if random.random() < 0.2: # 20% chance of failure that day
                unplanned_h = random.uniform(1.0, 5.0)
                avail -= (unplanned_h / 24.0)
            
            env['cimprod.kpi.snapshot'].create({
                'date': snapshot_date,
                'line_id': equip.zone_id.line_id.id,
                'equipment_id': equip.id,
                'availability': avail,
                'performance': perf,
                'quality': qual,
                'oee': avail * perf * qual,
                'mtbf_hours': random.uniform(150, 400),
                'mttr_hours': random.uniform(2, 8),
                'total_production_t': equip.nominal_rate_tph * 20 * random.uniform(0.8, 1.1),
                'total_downtime_h': (24 * (1 - avail)) + unplanned_h,
                'unplanned_downtime_h': unplanned_h,
            })

    # 3. Generate 30 days of detailed Shift Registers
    print("CIMPROD: Generating 30 days of detailed registers...")
    for i in range(30, 0, -1):
        reg_date = today - timedelta(days=i)
        
        for line in lines:
            for shift_rec in shifts:
                # Assignment
                group, chef, operators = re.get_group_for(reg_date, shift_rec.code, line.code, env)
                if not group:
                    continue
                
                # Create Register
                register = env['cimprod.shift.register'].create({
                    'line_id': line.id,
                    'shift_id': shift_rec.id,
                    'date': reg_date,
                    'group_id': group.id,
                    'chef_poste_id': chef.id,
                    'operator_ids': [(6, 0, operators.ids)],
                    'state': 'approved', # Seeded records are approved/locked
                })
                
                # Link prev for continuity
                register._link_previous_register()
                
                # Generate Events & Production for each equipment in this line
                line_equipments = equipments.filtered(lambda e: e.zone_id.line_id == line)
                
                for equip in line_equipments:
                    # Determine product
                    # Use existing current_product if available, otherwise pick a compatible one
                    prod = equip.current_product_id or products[0]
                    if equip.equipment_type == 'kiln': prod = products.filtered(lambda p: p.default_code == 'CLINK')[:1] or prod
                    if equip.equipment_type == 'ball_mill' and 'Ciment' in equip.zone_id.name:
                        prod = products.filtered(lambda p: 'CPJ' in p.default_code or 'CRP' in p.default_code)[0]
                    if 'Cru' in equip.zone_id.name: prod = products.filtered(lambda p: p.default_code == 'RAWMEAL')[:1] or prod

                    from odoo.fields import Datetime as OdooDatetime
                    base_ts_str = register.time_start
                    base_ts = OdooDatetime.from_string(base_ts_str)

                    # In-Service Event (Start of shift)
                    in_service_evt = env['cimprod.shift.event'].create({
                        'register_id': register.id,
                        'equipment_id': equip.id,
                        'event_type': 'in_service',
                        'date_start': base_ts_str,
                        'product_id': prod.id,
                        'storage_location_id': env.ref('stock.stock_location_stock').id,
                    })
                    
                    running_h = 8.0
                    stop_h = 0.0
                    
                    # Random Stop
                    if random.random() < 0.15: # 15% chance of stop in an 8h shift
                        reason = random.choice(stop_reasons.ids)
                        stop_duration = random.uniform(0.5, 3.0)
                        stop_start_dt = base_ts + timedelta(hours=random.uniform(1, 4))
                        stop_end_dt = stop_start_dt + timedelta(hours=stop_duration)
                        
                        # Close the in_service event at the moment the stop starts
                        in_service_evt.write({'date_end': OdooDatetime.to_string(stop_start_dt)})

                        env['cimprod.shift.event'].create({
                            'register_id': register.id,
                            'equipment_id': equip.id,
                            'event_type': 'stop',
                            'date_start': OdooDatetime.to_string(stop_start_dt),
                            'date_end': OdooDatetime.to_string(stop_end_dt),
                            'stop_reason_id': reason,
                            'incident_subtype': 'mechanical' if random.random() > 0.5 else 'process',
                        })
                        
                        # Restart
                        env['cimprod.shift.event'].create({
                            'register_id': register.id,
                            'equipment_id': equip.id,
                            'event_type': 'start',
                            'date_start': OdooDatetime.to_string(stop_end_dt),
                            'product_id': prod.id,
                            'storage_location_id': env.ref('stock.stock_location_stock').id,
                        })
                        
                        stop_h = stop_duration
                        running_h -= stop_h

                    # Production entry
                    qty = running_h * equip.nominal_rate_tph * random.uniform(0.85, 1.05)
                    env['cimprod.shift.production'].create({
                        'register_id': register.id,
                        'equipment_id': equip.id,
                        'product_id': prod.id,
                        'running_hours': running_h,
                        'stop_hours': stop_h,
                        'quantity_produced_t': qty,
                        'realization_t': qty * 0.98, # realization slightly less
                        'silo_id': product_to_silo.get(prod.id),
                    })
                    
                    # Stock entry
                    if prod.id in product_to_silo:
                        env['cimprod.shift.stock'].create({
                            'register_id': register.id,
                            'silo_id': product_to_silo[prod.id],
                            'stock_end_shift_t': random.uniform(1000, 4000),
                        })

    print("CIMPROD: Demo history generation complete.")
