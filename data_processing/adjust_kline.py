import time

import pandas as pd
from tqdm import tqdm
from database.db_utils import get_sqlalchemy_engine, insert_daily_hfq_kline_data
import json
import os
from sqlalchemy.sql import text

PROGRESS_FILE = "adjust_kline_progress.json"

def save_progress(trade_date):
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"last_success_date": str(trade_date)}, f)

def load_progress():
    if not os.path.exists(PROGRESS_FILE):
        return None
    with open(PROGRESS_FILE, "r") as f:
        data = json.load(f)
        return data.get("last_success_date")

def fetch_all_dates():
    engine = get_sqlalchemy_engine()
    sql = "SELECT DISTINCT trade_date FROM daily_raw_kline_data ORDER BY trade_date DESC"
    df = pd.read_sql(sql, engine)
    print("DEBUG: columns:", df.columns)
    print("DEBUG: head:", df.head())
    print("DEBUG: df type:", type(df))
    listtd = df['trade_date'].tolist()
    print("DEBUG: done fetch_all_dates")
    return listtd



def fetch_raw_kline_by_date(trade_date):
    engine = get_sqlalchemy_engine()  # 假设你已有此函数
    query = text("""
        SELECT ts_code, trade_date, open, high, low, close, vol, amount
        FROM daily_raw_kline_data
        WHERE trade_date = :trade_date
    """)
    # 绑定参数
    df = pd.read_sql(query, engine, params={'trade_date': trade_date})
    return df


def fetch_adj_factors_by_ts_codes(trade_date, ts_codes):
    engine = get_sqlalchemy_engine()
    # 查询所有相关股票的全部adj_factor用于算“最新因子”
    if len(ts_codes) == 0:  # 检查长度是否为 0
        return pd.DataFrame(columns=["ts_code", "trade_date", "adj_factor"])

    query = text("""
                 SELECT ts_code, trade_date, adj_factor
                 FROM daily_adj_factors
                 WHERE ts_code IN :ts_codes
                   AND trade_date = :trade_date
                 """)
    df = pd.read_sql(query, engine, params = {'ts_codes': tuple(ts_codes), 'trade_date': trade_date})
    return df


def adjust_kline_df(raw_kline_df, adj_factors_df, return_dataframe=False):
    # 输入验证
    if raw_kline_df.empty or adj_factors_df.empty:
        print("DEBUG: raw_kline_df 或 adj_factors_df 为空")
        return pd.DataFrame(columns=['ts_code', 'trade_date', 'open', 'high', 'low', 'close', 'vol', 'amount'])

    if raw_kline_df.duplicated(['ts_code', 'trade_date']).any():
        raise ValueError("raw_kline_df 中存在重复的 ts_code 和 trade_date 组合")
    if adj_factors_df.duplicated(['ts_code', 'trade_date']).any():
        raise ValueError("adj_factors_df 中存在重复的 ts_code 和 trade_date 组合")

    print(f"DEBUG: raw_kline_df 包含 {len(raw_kline_df)} 行, adj_factors_df 包含 {len(adj_factors_df)} 行")

    # 合并数据
    merged = pd.merge(raw_kline_df, adj_factors_df, on=["ts_code", "trade_date"], how="left")
    if merged['adj_factor'].isna().any():
        print("DEBUG: 存在缺失的 adj_factor，可能某些 ts_code 或 trade_date 无复权因子")
        merged = merged.dropna(subset=['adj_factor'])

    if merged.empty:
        print("DEBUG: 合并结果为空")
        return pd.DataFrame(columns=['ts_code', 'trade_date', 'open', 'high', 'low', 'close', 'vol', 'amount'])

    # 验证价格和复权因子
    for col in ['open', 'high', 'low', 'close']:
        if not pd.api.types.is_numeric_dtype(merged[col]):
            raise ValueError(f"{col} 列包含非数值数据")
        if (merged[col] <= 0).any():
            raise ValueError(f"{col} 列包含零或负值")
        if merged[col].isna().any():
            print(f"DEBUG: {col} 列包含缺失值，将被移除")
            merged = merged.dropna(subset=[col])

    if (merged['adj_factor'] <= 0).any():
        raise ValueError("adj_factor 包含零或负值")

    # 计算前复权价格
    for col in ['open', 'high', 'low', 'close']:
        merged[col] = (merged[col] * merged["adj_factor"])#.round(2)

    # 选择输出列
    out_cols = ['ts_code', 'trade_date', 'open', 'high', 'low', 'close', 'vol', 'amount']
    results = merged[out_cols]
    data_list = [tuple(x) for x in results.values]
    print(f"DEBUG: adjust_kline_df输出{len(data_list)}条，首条：{data_list[0] if data_list else None}")
    assert all(isinstance(x, tuple) for x in data_list), "data_list元素不是tuple"
    return data_list

def adjust_all_history_by_date(date=None, batch_size=5000):
    if date is None:
        date_list = fetch_all_dates()
        last_success_date = load_progress()
        if last_success_date:
            print(f"{time.time()} 断点续跑：将从 {last_success_date} 之前的日期继续处理")
            # 跳过已完成/已写入日期（含等于last_success_date本身）
            date_list = [d for d in date_list if str(d) < str(last_success_date)]
    else:
        date_list = [date]

    total = len(date_list)
    for idx, trade_date in enumerate(tqdm(date_list, desc="按日倒序处理", ncols=80)):
        print(f"{time.time()} 正在处理第{idx+1}/{total}天：{trade_date}")
        try:
            raw_kline_df = fetch_raw_kline_by_date(trade_date)
            print(f"{time.time()} 获取raw kline完成")
            if raw_kline_df.empty:
                print(f"{trade_date} 无K线数据，跳过")
                continue
            ts_codes = raw_kline_df['ts_code'].unique()
            adj_factors_df = fetch_adj_factors_by_ts_codes(trade_date, ts_codes)
            print(f"{time.time()} 获取adj factors 完成")
            if adj_factors_df.empty:
                print(f"{trade_date} 无复权因子，跳过")
                continue
            data_list = adjust_kline_df(raw_kline_df, adj_factors_df)
            print(
                f"DEBUG:{time.time()} {trade_date} data_list类型={type(data_list)}, 长度={len(data_list)}，样例={data_list[:2] if data_list else data_list}")
            assert isinstance(data_list, list), "adjust_kline_df返回的不是list"
            assert all(isinstance(x, tuple) for x in data_list), f"data_list元素不是tuple: {data_list[:2]}"
            for i in range(0, len(data_list), batch_size):
                insert_daily_hfq_kline_data(data_list[i:i + batch_size])
            print(f"{time.time()} {trade_date} 处理完成，写入{len(data_list)}条K线")
            save_progress(trade_date)
        except Exception as e:
            print(f"处理 {trade_date} 时发生异常：{e}")
            print("建议修正错误后重试，已自动保留断点进度。")
            break

#if __name__ == "__main__":
#    adjust_all_history_by_date()