"""Expected schemas for the RoadLens tables. Checks are explicit and honest: missing
values are reported, never silently filled."""
from __future__ import annotations

TABLES = {
    'karnataka_bengaluru_accidents_long.csv': {
        'label': 'Merged long table (district/unit + Bengaluru station)',
        'required': ['scope', 'region', 'year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes', 'source'],
        'numeric': ['year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes'],
        'non_negative': ['fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes'],
        'keys': ['scope', 'region', 'year'],
        'year_range': (2018, 2024),
        'allowed_scopes': ['Karnataka district/unit', 'Bengaluru station'],
        'consistency': {'sum': ['fatal_crashes', 'non_fatal_crashes'], 'equals': 'total_crashes'},
    },
    'karnataka_accident_features_long.csv': {
        'label': 'Feature table (cause, junction, vehicle)',
        'required': ['scope', 'region', 'year', 'feature_group', 'feature', 'feature_label', 'accidents', 'killed'],
        'numeric': ['year', 'accidents', 'killed'],
        'non_negative': ['accidents', 'killed'],
        'keys': ['region', 'year', 'feature_group', 'feature'],
        'year_range': (2023, 2024),
        'allowed_groups': ['cause', 'junction', 'vehicle'],
    },
    'karnataka_bengaluru_accidents_with_features.csv': {
        'label': 'Merged wide table with 2023/2024 features',
        'required': ['scope', 'region', 'year', 'total_crashes'],
        'numeric': ['year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes'],
        'non_negative': ['total_crashes', 'killed'],
        'keys': ['scope', 'region', 'year'],
        'year_range': (2018, 2024),
    },
    'karnataka_district_2020_2023.csv': {
        'label': 'Source extract: district crashes and deaths 2020-2023',
        'required': ['District', 'Road Crashes 2020', 'Deaths 2020', 'Road Crashes 2023', 'Deaths 2023'],
        'numeric': ['Road Crashes 2020', 'Deaths 2020', 'Road Crashes 2021', 'Deaths 2021',
                    'Road Crashes 2022', 'Deaths 2022', 'Road Crashes 2023', 'Deaths 2023'],
        'non_negative': ['Road Crashes 2020', 'Deaths 2020', 'Road Crashes 2023', 'Deaths 2023'],
        'keys': ['District'],
        'year_range': None,
    },
    'btp_station_2018_2020.csv': {
        'label': 'Bengaluru station source extract 2018-2020',
        'required': ['Zone', 'Station', '2018 - Total Cases', '2019 - Total Cases', '2020 - Total Cases'],
        'numeric': [],
        'non_negative': [],
        'keys': ['Zone', 'Station'],
        'year_range': None,
    },
    'btp_station_2021_2022.csv': {
        'label': 'Bengaluru station source extract 2021-2022',
        'required': ['Zone', 'Station', '2021 - Total Cases', '2022 - Total Cases'],
        'numeric': [],
        'non_negative': [],
        'keys': ['Zone', 'Station'],
        'year_range': None,
    },
}

OUTPUT_TABLES = {
    'model_comparison_results.csv': {
        'label': 'Model comparison results',
        'required': ['feature_set', 'model', 'MAE', 'RMSE'],
        'keys': ['feature_set', 'model'],
    },
    'model_predictions_2024.csv': {
        'label': '2024 leave-one-out backtest predictions and 2025 forecasts',
        'required': ['district', 'actual_2024_crashes', 'pred_baseline_2023', 'pred_best_model', 'pred_lasso_forecast_2025', 'pred_preferred_forecast_2025'],
        'keys': ['district'],
    },
}

# Unit-name variants that are documented and deliberately kept unchanged in source data.
KNOWN_NAME_VARIANTS = {
    'Kalaburagi city': 'Appears in the feature table with zero counts next to "Kalaburagi City". Kept as published; reported, not merged.',
}
