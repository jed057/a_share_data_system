import tushare as ts
from database.db_utils import insert_daily_raw_kline_data, insert_daily_adj_factors, insert_daily_fundamentals
from datetime import datetime, timedelta
from config.config import config
import os
import json
import time

PROGRESS_FILE = "tushare_job_progress.json"
RATE_LIMIT_SECONDS = 0.2  # 每秒最多一次请求


def get_last_trade_date(job_name):
    if not os.path.exists(PROGRESS_FILE):
        return None
    with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    date_str = data.get(job_name)
    if date_str:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    return None


def update_last_trade_date(job_name, trade_date):
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {}
    data[job_name] = trade_date.strftime("%Y-%m-%d")
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


class TushareProClient:
    def __init__(self):
        self.pro = ts.pro_api(config.TUSHARE_TOKEN)

    def fetch_daily_kline_of_date(self, trade_date):
        """
        拉取指定日期所有股票日K线数据
        trade_date: str, 格式 '20250906'
        """
        df = self.pro.daily(trade_date=trade_date)
        data_list = []
        for _, row in df.iterrows():
            data_list.append((
                row['ts_code'],
                row['trade_date'],
                row['open'],
                row['high'],
                row['low'],
                row['close'],
                row['vol'],
                row['amount']
            ))
        if data_list:
            insert_daily_raw_kline_data(data_list)
        return len(data_list)

    # 新增：复权因子
    def fetch_adj_factors_of_date(self, trade_date):
        """
        拉取指定日期所有股票的复权因子
        trade_date: str, 格式 '20250906'
        """
        df = self.pro.adj_factor(trade_date=trade_date)
        data_list = []
        for _, row in df.iterrows():
            data_list.append((
                row['ts_code'],
                row['trade_date'],
                row['adj_factor']
            ))
        if data_list:
            insert_daily_adj_factors(data_list)
        return len(data_list)

    def fetch_daily_fundamentals_of_date(self, trade_date):
        """
        拉取指定日期所有股票的 daily_basic（基本面）数据
        trade_date: str, 格式 '20250906'
        """
        df = self.pro.daily_basic(trade_date=trade_date,
                                  fields="ts_code,trade_date,pe_ttm,pb,turnover_rate,total_share,total_mv")
        data_list = []
        for _, row in df.iterrows():
            data_list.append((
                row['ts_code'],
                row['trade_date'],
                row.get('pe_ttm'),
                row.get('pb'),
                row.get('turnover_rate'),
                row.get('total_share'),
                row.get('total_mv')
            ))
        if data_list:
            insert_daily_fundamentals(data_list)
        return len(data_list)

def is_weekend(date_obj):
    return date_obj.weekday() >= 5  # 5=周六, 6=周日


def run_daily_job(job_name, fetch_func, start_date=None, until_date=None):
    if start_date is not None:
        current_date = datetime.strptime(start_date, "%Y-%m-%d").date()
    else:
        last_date = get_last_trade_date(job_name)
        if last_date:
            current_date = last_date - timedelta(days=1)
        else:
            current_date = datetime.today().date()

    if until_date is not None:
        until_date = datetime.strptime(until_date, "%Y-%m-%d").date()
    else:
        until_date = datetime(1990, 1, 1).date()

    client = TushareProClient()

    while current_date >= until_date:
        if is_weekend(current_date):
            print(f"{current_date} 是周末，跳过")
            current_date -= timedelta(days=1)
            continue
        fetch_date_str = current_date.strftime("%Y%m%d")
        try:
            cnt = fetch_func(fetch_date_str)
            if cnt > 0:
                update_last_trade_date(job_name, current_date)
                print(f"{fetch_date_str} {job_name} 拉取数: {cnt}")
            else:
                print(f"{fetch_date_str} {job_name} 没有数据")
        except Exception as e:
            print(f"{fetch_date_str} {job_name} 拉取失败: {e}")
        current_date -= timedelta(days=1)
        print(f"{fetch_date_str} {job_name} 拉取成功")
        time.sleep(RATE_LIMIT_SECONDS)


#if __name__ == "__main__":
    # 拉K线
#    run_daily_job("daily_raw_kline_data", TushareProClient().fetch_daily_kline_of_date)
    # 拉复权因子
#    run_daily_job("daily_adj_factors", TushareProClient().fetch_adj_factors_of_date)