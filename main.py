import argparse
from datetime import datetime
from data_collection.tdx_block import get_blocks
from data_collection.em_qfii_holding_stats import query_and_stats
from data_collection.tdx_block_txt_parser import parse_and_insert_blocks
from data_collection.tdx_dat_check import block_chk
from data_collection.tdx_parser import parse_tdx_xls
from data_collection.tushare_pro import run_daily_job, TushareProClient
from data_processing.adjust_kline import adjust_all_history_by_date
from data_processing.calc_indicators import calculate


def main():

    #get_blocks()
    # 全量历史处理
    #adjust_all_history_by_date()

    # 1. 每日盘后增量数据更新
    today = datetime.today().strftime('%Y-%m-%d')
    # 拉取日级别基本面数据
    run_daily_job("daily_fundamentals", TushareProClient().fetch_daily_fundamentals_of_date, start_date=today, until_date=today)
    # 可选参数until_date，比如"2010-01-01"
    run_daily_job("daily_raw_kline_data", TushareProClient().fetch_daily_kline_of_date, start_date=today, until_date=today)
    # 拉复权因子
    run_daily_job("daily_adj_factors", TushareProClient().fetch_adj_factors_of_date, start_date=today, until_date=today)

    # 2. 计算后复权价格
    adjust_all_history_by_date(date=today)

    # 3. 计算关键指标，支持并行处理
    calculate(today, num_processes=4)

    # 4. 从通达信xls导入其他数据
    parse_tdx_xls(f'd:\\new_tdx\\T0002\\export\\全部Ａ股{today.replace('-', '')}.xls')

    # 5. 查询外资并统计
    query_and_stats(today)

    # 6. 查询板块数据
    parse_and_insert_blocks()



if __name__ == '__main__':
    main()