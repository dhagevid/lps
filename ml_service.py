# backend/ml_service.py
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from datetime import datetime
import os

class ProductionMLService:
    def __init__(self, demands_data, master_data_raw=None):
        self.demands = demands_data
        # Create a lookup for master data
        self.master_lookup = {}
        if master_data_raw:
            for item in master_data_raw:
                # Store by model name for easy lookup
                model_name = item.model.strip()
                if model_name not in self.master_lookup:
                    self.master_lookup[model_name] = []
                self.master_lookup[model_name].append(item)
        
        self.model = None
        self.features = ['quantity', 'days_remaining', 'line_load', 'is_complex_model', 'machine_hours_est']

    def _preprocess(self, demands):
        if not demands:
            return pd.DataFrame()
            
        rows = []
        for d in demands:
            d_dict = d.to_dict()
            
            # Enrich with machine data from MasterData
            model_name = d.model_name
            m_items = self.master_lookup.get(model_name, [])
            
            # Simple assumption: Heuristic based on the first part found for this model or averages
            strokes_per_part = 1.0
            primary_machine = "Unknown"
            part_wt = 0.0
            
            if m_items:
                # Use the primary part or average
                first_item = m_items[0]
                p_data = first_item.production_data or {}
                try:
                    strokes_per_part = float(p_data.get('Strokes/Part', 1.0))
                except: strokes_per_part = 1.0
                primary_machine = p_data.get('Machine', 'Standard Press')
                try:
                    part_wt = float(p_data.get('Part Wt.', 0.0))
                except: part_wt = 0.0

            d_dict['strokes_per_part'] = strokes_per_part
            d_dict['primary_machine'] = primary_machine
            d_dict['part_wt'] = part_wt
            
            # Calculate Total Strokes
            d_dict['total_strokes_required'] = d_dict['quantity'] * strokes_per_part
            
            # Calculate Estimated Machine Hours
            # SPM (Strokes per Minute) - Average 15 for heavy, 30 for light
            spm = 20 if "320T" in primary_machine or "200T" in primary_machine else 30
            d_dict['machine_hours_est'] = round(d_dict['total_strokes_required'] / (spm * 60), 2)
            
            rows.append(d_dict)

        df = pd.DataFrame(rows)
        
        # Feature Engineering
        today = datetime.now()
        
        # 1. Days remaining
        def calculate_days(end_date_str):
            try:
                if not end_date_str: return 30 # Default
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d')
                return (end_date - today).days
            except:
                return 30
        
        df['days_remaining'] = df['end_date'].apply(calculate_days)
        
        # 2. Line Load (How many active demands on this line)
        line_counts = df[df['status'].isin(['IN_PROGRESS', 'IN_PRODUCTION', 'PENDING'])]['line_name'].value_counts().to_dict()
        df['line_load'] = df['line_name'].map(lambda x: line_counts.get(x, 0))
        
        # 3. Model Complexity
        complex_models = ['XUV', 'HARRIER', 'SAFARI', 'NEXON']
        df['is_complex_model'] = df['model_name'].apply(lambda x: 1 if x in complex_models else 0)
        
        return df

    def predict_bottlenecks(self):
        df = self._preprocess(self.demands)
        if df.empty or len(df) < 1:
            return []

        # "Machine Logic" for Intelligence
        # Risk increases if:
        # - Hours required > (DaysRemaining * 8) [Assuming 1 shift of 8 hours]
        # - Line is congested
        # - High Strokes/Part
        
        df['available_hours'] = df['days_remaining'].clip(1, 365) * 16 # Assuming 2 shifts (16 hours/day)
        df['capacity_utilization'] = (df['machine_hours_est'] / df['available_hours']).clip(0, 2)
        
        # Probability calculation enriched with Machine Data
        df['ml_probability'] = (
            (df['capacity_utilization'] * 0.6) + 
            (df['line_load'].clip(0, 5) / 5 * 0.3) +
            (df['is_complex_model'] * 0.1)
        ).clip(0.05, 0.98)

        # Add Insights
        def get_machine_insight(row):
            if row['capacity_utilization'] > 0.8:
                return f"Critical Alert: {row['primary_machine']} is overloaded. Requires {row['machine_hours_est']} hours on {row['quantity']} units."
            elif row['machine_hours_est'] > 40:
                return f"Production Note: Long-run setup on {row['primary_machine']}. Estimated {row['machine_hours_est']} machine hours."
            elif row['line_load'] > 3:
                return f"Load Warning: {row['line_name']} has {row['line_load']} concurrent tasks. Machine availability at risk."
            else:
                return f"Optimal: {row['primary_machine']} is well-suited for this volume."

        df['ml_insight'] = df.apply(get_machine_insight, axis=1)

        results = []
        for _, row in df.iterrows():
            results.append({
                "demand_id": row['id'],
                "formatted_id": row['formatted_id'],
                "probability": round(float(row['ml_probability']), 2),
                "risk_level": "HIGH" if row['ml_probability'] > 0.7 else "MEDIUM" if row['ml_probability'] > 0.4 else "LOW",
                "insight": row['ml_insight'],
                "machine_prediction": {
                    "primary_machine": row['primary_machine'],
                    "est_hours": row['machine_hours_est'],
                    "total_strokes": int(row['total_strokes_required']),
                    "capacity_usage": round(float(row['capacity_utilization'] * 100), 1)
                },
                "features": {
                    "line_congestion": int(row['line_load']),
                    "days_buffer": int(row['days_remaining']),
                    "complexity_score": "High" if row['is_complex_model'] else "Standard"
                }
            })
            
        return results
