import unittest
from pathlib import Path
import sys
import json
import pandas as pd

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'scripts'))
from analyze import feature_frame, metrics, MARTS

class AnalysisTests(unittest.TestCase):
    def test_future_changes_cannot_move_features(self):
        y = pd.read_csv(MARTS/'daily_demand.csv', parse_dates=['pickup_date']).set_index('pickup_date')
        before = feature_frame(y)
        y.loc['2025-10-01':,'trips'] = 0
        pd.testing.assert_frame_equal(before.loc[:'2025-10-01'],feature_frame(y).loc[:'2025-10-01'])

    def test_reconcile(self):
        q = json.loads((root/'reports/quality_report.json').read_text())
        self.assertEqual(pd.read_csv(MARTS/'data_quality.csv').records.sum(), q['raw_records'])
        for table in ['fact_daily_zone','fact_zone_summary','fact_explorer','segment_economics']:
            df = pd.read_csv(MARTS/(table+'.csv'))
            self.assertEqual(df.trips.sum(), q['eligible_trips'])
            self.assertAlmostEqual(df.fare_amount.sum(),843216635.21,places=2)

    def test_selection_and_scoring(self):
        df = pd.read_csv(root/'reports/all_model_predictions.csv')
        v = df[df.split=='Validation']
        t = df[df.split=='Test']
        self.assertLess(v.date.max(), t.date.min())
        self.assertEqual(len(t),92)
        best = min(['Ridge','Gradient boosting','Seasonal naive','Weekday average'],
                   key=lambda n: (v.actual-v[n]).abs().sum())
        self.assertEqual(best,'Ridge')
        self.assertAlmostEqual(metrics(t.actual,t[best])['wape'],0.06571931,places=6)
        daily = pd.read_csv(MARTS/'daily_demand.csv')
        self.assertEqual(list(t['Seasonal naive']),list(daily.trips.shift(7).tail(92)))
