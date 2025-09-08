from indicators.base_indicator import BaseIndicator
import pandas as pd
import numpy as np


class FRVPIndicator(BaseIndicator):
    def __init__(self, config):
        super().__init__(config)
        self.bins = 50
        self.va_percentage = 0.8

    def calculate(self, df, start_date=None, end_date=None):
        """
        Calculate Fixed Range Volume Profile (FRVP) to get POC, VAH, VAL within specified date range.
        """
        if df.empty:
            print("Empty DataFrame, skipping FRVP calculation")
            return {"POC": None, "VAH": None, "VAL": None}

        try:
            # Convert dates to datetime
            df['trade_date'] = pd.to_datetime(df['trade_date'])
            if start_date:
                start_date = pd.to_datetime(start_date)
                df = df[df['trade_date'] >= start_date]
            if end_date:
                end_date = pd.to_datetime(end_date)
                df = df[df['trade_date'] <= end_date]

            if df.empty:
                print(f"No data in date range {start_date} to {end_date}, skipping FRVP")
                return {"POC": None, "VAH": None, "VAL": None}

            # Log data range
            print(f"Calculating FRVP for {len(df)} rows from {df['trade_date'].min()} to {df['trade_date'].max()}")

            # Create price bins
            df['price_bin'] = pd.cut(df['close'], bins=self.bins, precision=2)
            bin_edges = pd.cut(df['close'], bins=self.bins).cat.categories
            bin_midpoints = bin_edges.mid

            # Group by bins and sum volume
            profile = df.groupby('price_bin', observed=False)['vol'].sum().reset_index(name='vol')
            profile['price_mid'] = profile['price_bin'].apply(lambda x: x.mid)

            # Sort by price for correct order
            profile = profile.sort_values('price_mid')

            # Total volume
            total_volume = profile['vol'].sum()

            # POC: price with max volume
            poc_index = profile['vol'].idxmax()
            poc = profile['price_mid'].iloc[poc_index]

            # Value Area: expand from POC to cover va_percentage volume
            va_volume_threshold = self.va_percentage * total_volume
            profile_sorted = profile.sort_values('vol', ascending=False).reset_index(drop=True)

            # Start from POC
            va_volume = profile_sorted['vol'].iloc[0]
            va_prices = [profile_sorted['price_mid'].iloc[0]]

            # Expand to neighbors (up and down)
            up_index = poc_index + 1
            down_index = poc_index - 1
            while va_volume < va_volume_threshold:
                if up_index < len(profile) and down_index >= 0:
                    up_volume = profile['vol'].iloc[up_index]
                    down_volume = profile['vol'].iloc[down_index]
                    if up_volume > down_volume:
                        va_volume += up_volume
                        va_prices.append(profile['price_mid'].iloc[up_index])
                        up_index += 1
                    else:
                        va_volume += down_volume
                        va_prices.append(profile['price_mid'].iloc[down_index])
                        down_index -= 1
                elif up_index < len(profile):
                    va_volume += profile['vol'].iloc[up_index]
                    va_prices.append(profile['price_mid'].iloc[up_index])
                    up_index += 1
                elif down_index >= 0:
                    va_volume += profile['vol'].iloc[down_index]
                    va_prices.append(profile['price_mid'].iloc[down_index])
                    down_index -= 1
                else:
                    break  # No more bins

            vah = max(va_prices)
            val = min(va_prices)

            print(f"Calculated FRVP: POC={poc:.2f}, VAH={vah:.2f}, VAL={val:.2f}")
            return {"POC": poc, "VAH": vah, "VAL": val}
        except Exception as e:
            print(f"FRVP calculation failed: {e}")
            raise