"""Anomaly / Predictive Maintenance Engine — IsolationForest per equipment."""

import json
import pickle
import logging
from datetime import datetime, timedelta
from base64 import b64encode, b64decode

try:
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

_logger = logging.getLogger(__name__)

# Minimum history required to train a model (days)
MIN_TRAINING_DAYS = 7
# Anomaly score thresholds
ANOMALY_THRESHOLDS = {'low': 0.4, 'medium': 0.7, 'high': 1.0}


def _get_equipment_features(equipment, date, env):
    """Extract features for anomaly detection from equipment events on given date."""
    Event = env['cimprod.shift.event']
    ShiftProduction = env['cimprod.shift.production']

    events = Event.search([
        ('equipment_id', '=', equipment.id),
        ('register_id.date', '=', date.isoformat()),
    ])

    production = ShiftProduction.search([
        ('equipment_id', '=', equipment.id),
        ('register_id.date', '=', date.isoformat()),
    ])

    features = {
        'num_stops': len(events.filtered(lambda e: e.event_type == 'stop')),
        'total_stop_duration_h': sum(e.duration_minutes or 0 for e in events if e.event_type == 'stop') / 60.0,
        'running_hours': sum(p.running_hours or 0 for p in production),
        'stop_hours': sum(p.stop_hours or 0 for p in production),
        'total_production_t': sum(p.quantity_produced_t or 0 for p in production),
        'equipment_age_days': (datetime.now().date() - equipment.installation_date.date()).days if equipment.installation_date else 0,
        'maintenance_overdue_days': max(0, (datetime.now().date() - equipment.last_maintenance_date.date()).days) if equipment.last_maintenance_date else 0,
        'cumulative_hours': equipment.cumulative_hours or 0,
    }

    # Add ratios to avoid division by zero
    if features['running_hours'] > 0:
        features['availability_ratio'] = features['running_hours'] / (features['running_hours'] + features['stop_hours']) if (features['running_hours'] + features['stop_hours']) > 0 else 0
        features['production_per_hour'] = features['total_production_t'] / features['running_hours']
    else:
        features['availability_ratio'] = 0
        features['production_per_hour'] = 0

    return features


def _get_training_data(equipment, env, min_days=MIN_TRAINING_DAYS):
    """Fetch historical features for the past N days."""
    Register = env['cimprod.shift.register']

    cutoff_date = (datetime.now().date() - timedelta(days=min_days))
    registers = Register.search([
        ('equipment_id.id', '=', equipment.id),
        ('date', '>=', cutoff_date.isoformat()),
    ])

    if not registers:
        return None

    data = []
    feature_names = None

    for reg in registers:
        features = _get_equipment_features(equipment, reg.date, env)
        if feature_names is None:
            feature_names = list(features.keys())
        data.append([features.get(fn, 0) for fn in feature_names])

    return data, feature_names


def score_equipment(equipment, env):
    """Return (score, risk_level, features_dict) for today's snapshot."""
    if not HAS_SKLEARN:
        _logger.warning("scikit-learn not installed. Anomaly detection disabled.")
        return 0.0, 'low', '{}'

    # Get today's features
    today = datetime.now().date()
    features = _get_equipment_features(equipment, today, env)

    # Try to load and use existing model
    model_entry = env['ir.attachment'].search([
        ('name', '=', f'anomaly_model_{equipment.id}'),
        ('res_model', '=', 'cimprod.production.equipment'),
        ('res_id', '=', equipment.id),
    ], limit=1)

    if model_entry:
        try:
            model_data = b64decode(model_entry.datas)
            model, scaler, feature_names = pickle.loads(model_data)

            # Prepare feature vector
            feature_vector = [[features.get(fn, 0) for fn in feature_names]]
            feature_vector = scaler.transform(feature_vector)

            # Score the sample
            score = -model.score_samples(feature_vector)[0]

            # Normalize score to [0, 1]
            score = min(1.0, max(0.0, score / 2.0))

            # Determine risk level
            if score >= ANOMALY_THRESHOLDS['high']:
                risk = 'high'
            elif score >= ANOMALY_THRESHOLDS['medium']:
                risk = 'medium'
            else:
                risk = 'low'

            return score, risk, json.dumps(features)
        except Exception as exc:
            _logger.error(f"Failed to score equipment {equipment.id}: {exc}")

    # No model exists, return neutral score
    return 0.0, 'low', json.dumps(features)


def train_model(equipment, env):
    """Train and persist the IsolationForest model for one equipment."""
    if not HAS_SKLEARN:
        _logger.warning("scikit-learn not installed. Model training skipped.")
        return False

    training_data = _get_training_data(equipment, env, MIN_TRAINING_DAYS)
    if not training_data:
        _logger.info(f"Insufficient data to train model for equipment {equipment.id}")
        return False

    data, feature_names = training_data

    if len(data) < 3:  # Need minimum samples
        _logger.info(f"Not enough samples ({len(data)}) to train model for equipment {equipment.id}")
        return False

    try:
        # Train IsolationForest
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(data)

        model = IsolationForest(
            contamination=0.1,
            random_state=42,
            n_estimators=100,
        )
        model.fit(scaled_data)

        # Serialize and save
        model_tuple = (model, scaler, feature_names)
        model_data = pickle.dumps(model_tuple)
        model_encoded = b64encode(model_data).decode('utf-8')

        # Delete old model if exists
        old_models = env['ir.attachment'].search([
            ('name', '=', f'anomaly_model_{equipment.id}'),
            ('res_model', '=', 'cimprod.production.equipment'),
            ('res_id', '=', equipment.id),
        ])
        old_models.unlink()

        # Create new attachment
        env['ir.attachment'].create({
            'name': f'anomaly_model_{equipment.id}',
            'datas': model_encoded,
            'datas_fname': f'anomaly_model_{equipment.id}.pkl',
            'res_model': 'cimprod.production.equipment',
            'res_id': equipment.id,
        })

        _logger.info(f"Trained anomaly model for equipment {equipment.id} with {len(data)} samples")
        return True

    except Exception as exc:
        _logger.error(f"Failed to train model for equipment {equipment.id}: {exc}")
        return False


def explain(equipment, date, env):
    """Return top contributing features for a given equipment/date score."""
    features = _get_equipment_features(equipment, date, env)

    # Simple explanation: rank features by absolute value
    sorted_features = sorted(
        features.items(),
        key=lambda x: abs(x[1] if isinstance(x[1], (int, float)) else 0),
        reverse=True
    )

    return {
        'date': date.isoformat(),
        'equipment_id': equipment.id,
        'equipment_code': equipment.code,
        'top_features': [
            {'name': name, 'value': value}
            for name, value in sorted_features[:5]
        ],
    }
