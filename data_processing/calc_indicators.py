import os
import json
import pandas as pd
import numpy as np

from tqdm import tqdm

from database.db_utils import get_sqlalchemy_engine, insert_daily_key_tech_factors
from indicators.frvp import FRVPIndicator
from indicators.anchored_vwap import AnchoredVWAPIndicator
import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed

def calculate(trade_date, num_processes=None):
    if num_processes is None:
        num_processes = multiprocessing.cpu_count()

    print(f"[START] Tech indicators calculation for trade_date: {trade_date}")
    engine = get_sqlalchemy_engine()
    print("[INFO] Loading stock list for the day...")
    # 只获取当天有数据的股票列表
    ts_code_list = pd.read_sql(
        f"SELECT DISTINCT ts_code FROM daily_hfq_kline_data WHERE trade_date = '{trade_date}' ORDER BY ts_code ASC",
        engine
    )['ts_code'].tolist()
    print(f"[INFO] Found {len(ts_code_list)} stocks with kline data on {trade_date}.")

    # 计算一年前的日期
    trade_date_dt = pd.to_datetime(trade_date)
    one_year_ago = (trade_date_dt - pd.DateOffset(years=1)).strftime("%Y-%m-%d")

    total_stocks = len(ts_code_list)
    print(f"总共需要处理 {total_stocks} 只股票，使用 {num_processes} 个进程并行")

    if total_stocks == 0:
        print("无股票需要处理，直接退出")
        return

    if num_processes == 1:
        # 串行处理，保留原逻辑
        print("[INFO] Loading fundamentals data for all stocks in the past year up to trade_date...")
        fund_df = pd.read_sql(
            f"""
            SELECT trade_date, ts_code, turnover_rate 
            FROM daily_fundamentals 
            WHERE trade_date >= '{one_year_ago}' AND trade_date <= '{trade_date}'
            """,
            engine
        )
        #fund_df['ts_code'] = fund_df['ts_code'].apply(norm_code_to_tushare)
        fund_df['trade_date'] = pd.to_datetime(fund_df['trade_date'])
        fund_df.set_index(['ts_code', 'trade_date'], inplace=True, drop=False)

        result_rows = []
        print("[INFO] Starting per-stock calculation...")
        for idx, ts_code in enumerate(tqdm(ts_code_list), 1):
            # 读取该股票全部历史K线
            kline_df = pd.read_sql(
                f"SELECT trade_date, ts_code, open, high, low, close, vol FROM daily_hfq_kline_data "
                f"WHERE ts_code = '{ts_code}' AND trade_date <= '{trade_date}' ORDER BY trade_date",
                engine
            )
            if kline_df.empty:
                print(f"[WARN] No kline for {ts_code} on {trade_date}, skipping.")
                continue
            kline_df['trade_date'] = pd.to_datetime(kline_df['trade_date'])
            kline_df.set_index('trade_date', inplace=True, drop=False)

            # 读取该股票的fundamentals
            turn_hist = None
            if ts_code in fund_df.index.get_level_values(0):
                turn_hist = fund_df.loc[ts_code]
                turn_hist = turn_hist[turn_hist['trade_date'] <= pd.to_datetime(trade_date)]

            try:
                row = _calc_stock_all_factors(ts_code, kline_df, turn_hist, pd.to_datetime(trade_date))
                result_rows.append(row)
            except Exception as e:
                print(f"[ERROR] Exception for {ts_code} on {trade_date}: {e}")
                raise
    else:
        # 并行处理
        result_rows = []
        with ProcessPoolExecutor(max_workers=num_processes) as executor:
            futures = [executor.submit(process_stock, ts_code, trade_date, one_year_ago) for ts_code in ts_code_list]
            for future in tqdm(as_completed(futures), total=total_stocks, desc="[INFO] Starting per-stock calculation..."):
                try:
                    row = future.result()
                    if row is not None:
                        result_rows.append(row)
                except Exception as e:
                    print(f"[ERROR] Exception in parallel processing: {e}")
                    raise

    result_df = pd.DataFrame(result_rows)
    result_df = result_df.sort_values(['ts_code', 'trade_date']).reset_index(drop=True)
    print(f"[INFO] Calculation finished. Total stocks processed: {len(result_df)}")

    print("[INFO] Writing results to database...")
    insert_daily_key_tech_factors(result_df.itertuples(index=False, name=None))
    print("[DONE] All results written to daily_key_tech_factors.")

def process_stock(ts_code, trade_date, one_year_ago):
    engine = get_sqlalchemy_engine()  # 每个进程独立获取引擎
    # 加载该股票的 kline 数据
    kline_df = pd.read_sql(
        f"SELECT trade_date, ts_code, open, high, low, close, vol FROM daily_hfq_kline_data "
        f"WHERE ts_code = '{ts_code}' AND trade_date <= '{trade_date}' ORDER BY trade_date",
        engine
    )
    if kline_df.empty:
        print(f"[WARN] No kline for {ts_code} on {trade_date}, skipping.")
        return None
    kline_df['trade_date'] = pd.to_datetime(kline_df['trade_date'])
    kline_df.set_index('trade_date', inplace=True, drop=False)

    # 加载该股票的 fund 数据
    fund_df = pd.read_sql(
        f"""
        SELECT trade_date, ts_code, turnover_rate 
        FROM daily_fundamentals 
        WHERE ts_code = '{ts_code}' AND trade_date >= '{one_year_ago}' AND trade_date <= '{trade_date}'
        """,
        engine
    )
    turn_hist = None
    if not fund_df.empty:
        fund_df['trade_date'] = pd.to_datetime(fund_df['trade_date'])
        turn_hist = fund_df.set_index('trade_date')
        turn_hist = turn_hist[turn_hist.index <= pd.to_datetime(trade_date)]

    try:
        row = _calc_stock_all_factors(ts_code, kline_df, turn_hist, pd.to_datetime(trade_date))
        return row
    except Exception as e:
        print(f"[ERROR] Exception for {ts_code} on {trade_date}: {e}")
        raise

def _calc_stock_all_factors(ts_code, kline_hist, turn_hist, trade_date):
    df = kline_hist.copy()
    df = df[['trade_date', 'open', 'high', 'low', 'close', 'vol']]
    # 推荐只保留 index 或 column 的一种，不要两者都有
    #df = df.sort_values('trade_date')
    df = df.set_index('trade_date', drop=True)  # drop掉列，不再保留trade_date为列
    # 下面不用再 sort_values('trade_date') 了
    today_row = df.loc[trade_date]
    factors = {
        'ts_code': ts_code,
        'trade_date': trade_date.date()
    }
    for n in [5, 10, 30, 60, 120, 250]:
        col = f'ma{n}'
        try:
            factors[col] = df['close'].rolling(n).mean().iloc[-1]
        except Exception:
            factors[col] = np.nan
    try:
        factors['volume_5'] = df['vol'].rolling(5).mean().iloc[-1]
    except Exception:
        factors['volume_5'] = np.nan
    try:
        factors['volume_30'] = df['vol'].rolling(30).mean().iloc[-1]
    except Exception:
        factors['volume_30'] = np.nan
    glue5_list = [factors['ma5'], factors['ma10'], factors['ma30'], factors['ma60'], factors['ma120']]
    if np.any(pd.isna(glue5_list)):
        factors['glue5_pct'] = np.nan
    else:
        factors['glue5_pct'] = (max(glue5_list) / min(glue5_list) - 1) * 100
    glue6_list = glue5_list + [factors['ma250']]
    if np.any(pd.isna(glue6_list)):
        factors['glue6_pct'] = np.nan
    else:
        factors['glue6_pct'] = (max(glue6_list) / min(glue6_list) - 1) * 100
    # 高低均线及布林带
    try:
        factors['hh'] = df['high'].rolling(30).mean().iloc[-1]
        factors['ll'] = df['low'].rolling(30).mean().iloc[-1]
        std_h = df['high'].rolling(30).std().iloc[-1]
        std_l = df['low'].rolling(30).std().iloc[-1]
        for n in [1, 2, 3]:
            factors[f'h{n}b'] = factors['hh'] + n * std_h
            factors[f'l{n}b'] = factors['ll'] - n * std_l
    except Exception:
        for name in ['hh', 'll', 'h1b', 'l1b', 'h2b', 'l2b', 'h3b', 'l3b']:
            factors[name] = np.nan
    if turn_hist is not None and trade_date in turn_hist.index:
        try:
            turn_hist = turn_hist.sort_index()
            trade_date = pd.to_datetime(trade_date)  # 保证类型一致
            #print(turn_hist.tail(100))
            #print(len(turn_hist))
            #print(turn_hist.index)
            #print(trade_date)
            tov = turn_hist['turnover_rate']
            rollingtov = tov.rolling(90)
            sumtov = rollingtov.sum()

            factors['turnover_90'] = turn_hist['turnover_rate'].rolling(90).sum().loc[trade_date] * 0.01
        except Exception:
            factors['turnover_90'] = np.nan
    else:
        factors['turnover_90'] = np.nan
    try:
        close = df['close']
        close_shift = close.shift(1)
        logret = np.log(close / close_shift)
        daily_vol = logret.rolling(90).std().iloc[-1]
        factors['daily_volatility'] = daily_vol
        factors['volatility_90'] = daily_vol * np.sqrt(90) if not np.isnan(daily_vol) else np.nan
    except Exception:
        factors['daily_volatility'] = np.nan
        factors['volatility_90'] = np.nan
    if (
        not np.isnan(factors['turnover_90']) and
        not np.isnan(factors['volatility_90']) and
        factors['volatility_90'] != 0
    ):
        factors['turnover_per_volatility_90'] = factors['turnover_90'] / factors['volatility_90']
    else:
        factors['turnover_per_volatility_90'] = np.nan
    try:
        frvp = FRVPIndicator({"bins": 50, "va_percentage": 0.8})
        frvp_res = frvp.calculate(df.reset_index(), start_date=df.index.min(), end_date=trade_date)
        factors['vah'] = frvp_res.get('VAH', np.nan)
        factors['val'] = frvp_res.get('VAL', np.nan)
        factors['poc'] = frvp_res.get('POC', np.nan)
    except Exception as e:
        print(f"[WARN] FRVP failed for {ts_code}: {e}")
        factors['vah'] = factors['val'] = factors['poc'] = np.nan
    try:
        vwap = AnchoredVWAPIndicator({})
        df_vwap = df.reset_index()
        vwap_res = vwap.calculate(df_vwap, anchor_date=df_vwap['trade_date'].min())
        vwap_val = vwap_res.get('vwap', np.nan)
        factors['vwap'] = vwap_val
        if not np.isnan(vwap_val):
            typ_price = (df['high'] + df['low'] + df['close']) / 3
            cumvol = df['vol'].cumsum()
            vwap_series = (typ_price * df['vol']).cumsum() / cumvol
            std_ = vwap_series.std()
            factors['vwap_u1'] = vwap_val + std_
            factors['vwap_l1'] = vwap_val - std_
        else:
            factors['vwap_u1'] = np.nan
            factors['vwap_l1'] = np.nan
    except Exception as e:
        print(f"[WARN] VWAP failed for {ts_code}: {e}")
        factors['vwap'] = factors['vwap_u1'] = factors['vwap_l1'] = np.nan
    return factors