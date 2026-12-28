import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression, RidgeCV, LassoCV
from sklearn.neighbors import KNeighborsRegressor
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error

df = pd.read_csv('files/karnataka_bengaluru_accidents_with_features.csv', dtype={'year': int})
dist = df[df['scope'].str.startswith('Karnataka')].copy()
d23 = dist[dist['year'] == 2023].set_index('region')
d24 = dist[dist['year'] == 2024].set_index('region')

regions = sorted(set(d23.index) & set(d24.index))
print('districts:', len(regions))

feature_cols = ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes'] + \
               [c for c in dist.columns if c.endswith('_accidents') or c.endswith('_killed')]
feature_cols = [c for c in feature_cols if c in d23.columns]

X = d23.loc[regions, feature_cols].apply(pd.to_numeric, errors='coerce').fillna(0.0)
y = pd.to_numeric(d24.loc[regions, 'total_crashes'], errors='coerce')

# Drop constant columns (all same value across districts)
keep = [c for c in feature_cols if X[c].nunique() > 1]
X = X[keep]
print('features used:', len(keep), '| target mean:', round(y.mean(), 1))

# 2024 actual vs 2023 actual (persistence baseline)
prev = X['total_crashes'].values
actual = y.values

def metrics(name, pred):
    pred = np.asarray(pred)
    return {
        'model': name,
        'R2': r2_score(actual, pred),
        'MAE': mean_absolute_error(actual, pred),
        'RMSE': np.sqrt(mean_squared_error(actual, pred)),
        'MAPE_%': np.mean(np.abs((actual - pred) / actual)) * 100,
    }

loo = LeaveOneOut()
results = []
results.append(metrics('Baseline: same as 2023', prev))

models = {
    'Linear Regression': make_pipeline(StandardScaler(), LinearRegression()),
    'Ridge (CV alpha)': make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 30))),
    'Lasso (CV alpha)': make_pipeline(StandardScaler(), LassoCV(cv=5, random_state=42, max_iter=50000)),
    'KNN (k=5)': make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=5)),
    'SVR (RBF)': make_pipeline(StandardScaler(), SVR(C=100, epsilon=5, gamma='scale')),
    'Random Forest': RandomForestRegressor(n_estimators=500, random_state=42, max_features='sqrt'),
    'Gradient Boosting': GradientBoostingRegressor(n_estimators=200, max_depth=2, learning_rate=0.05, random_state=42),
}

preds_by_model = {'Baseline: same as 2023': prev}
for name, model in models.items():
    pred = cross_val_predict(model, X.values, actual, cv=loo)
    preds_by_model[name] = pred
    results.append(metrics(name, pred))

res = pd.DataFrame(results).sort_values('MAE')
pd.set_option('display.width', 160)
print()
print(res.to_string(index=False, float_format=lambda v: f'{v:8.2f}'))

# Fit best non-baseline model on all 38 districts to show drivers
best_name = res[res['model'] != 'Baseline: same as 2023'].iloc[0]['model']
print('\nBest learned model:', best_name)
model = models[best_name]
model.fit(X.values, actual)

# coefficients / importances
if hasattr(model[-1] if hasattr(model, '__getitem__') else model, 'coef_'):
    est = model[-1]
    coefs = pd.Series(np.ravel(est.coef_), index=keep).sort_values(key=np.abs, ascending=False)
    print('Top coefficients (standardised features):')
    print(coefs.head(10).round(2).to_string())
elif hasattr(model, 'feature_importances_'):
    imp = pd.Series(model.feature_importances_, index=keep).sort_values(ascending=False)
    print('Top feature importances:')
    print(imp.head(10).round(3).to_string())

out = res.copy()
with open('files/model_comparison_results.csv', 'w', newline='', encoding='utf-8') as f:
    out.to_csv(f, index=False)

# Save per-district predictions of best model + baseline
detail = pd.DataFrame({
    'district': regions,
    'actual_2024_crashes': actual,
    'pred_baseline_2023': prev,
    'pred_best_model': np.round(preds_by_model[best_name], 1),
})
detail['error_best'] = detail['pred_best_model'] - detail['actual_2024_crashes']
detail.to_csv('files/model_predictions_2024.csv', index=False)
print('\nSaved results and per-district predictions to files/.')
