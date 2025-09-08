from indicators.base_indicator import BaseIndicator

import pandas as pd


class AnchoredVWAPIndicator(BaseIndicator):
    def __init__(self, config):
        super().__init__(config)

    def calculate(self, df, anchor_date=None):
        """
        Calculate Anchored VWAP from anchor_date to latest date.
        """
        if df.empty:
            print("Empty DataFrame, skipping Anchored VWAP calculation")
            return {"vwap": None}

        try:
            # Filter data from anchor_date and create a copy
            df = df[df['trade_date'] >= pd.to_datetime(anchor_date)].copy()
            if df.empty:
                print(f"No data after anchor_date {anchor_date}")
                return {"vwap": None}

            # Log data range and rows
            print(f"Calculating Anchored VWAP for {len(df)} rows from {df['trade_date'].min()} to {df['trade_date'].max()}")

            # Calculate typical price and price-volume
            df.loc[:, 'typical_price'] = (df['high'] + df['low'] + df['close']) / 3
            df.loc[:, 'price_volume'] = df['typical_price'] * df['vol']

            # Calculate VWAP
            vwap = df['price_volume'].cumsum() / df['vol'].cumsum()
            print(f"Calculated Anchored VWAP: {vwap.iloc[-1]:.2f}")
            return {"vwap": vwap.iloc[-1]}
        except Exception as e:
            print(f"Anchored VWAP calculation failed: {e}")
            raise