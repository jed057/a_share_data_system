import argparse
from data_collection.tdx_parser import parse_tdx_xls
from data_collection.tushare_pro import run_daily_job, TushareProClient
from data_processing.adjust_kline import adjust_all_history_by_date
from data_processing.calc_indicators import calculate


def main():
    calculate("2025-09-05")

    # 全量历史处理
    #adjust_all_history_by_date()

    # 拉取日级别基本面数据
    #run_daily_job("daily_fundamentals", TushareProClient().fetch_daily_fundamentals_of_date)
    # 可选参数until_date，比如"2010-01-01"
    #run_daily_job("daily_raw_kline_data", TushareProClient().fetch_daily_kline_of_date)
    # 拉复权因子
    #run_daily_job("daily_adj_factors", TushareProClient().fetch_adj_factors_of_date)


    #parser = argparse.ArgumentParser()
    #parser.add_argument('--parse_tdx', type=str, help='Path to TDX XLS file')
    #args = parser.parse_args()
    #parse_tdx_xls('C:\全部Ａ股20250905.xls')
    #if args.parse_tdx:
        #parse_tdx_xls(args.parse_tdx)

if __name__ == '__main__':
    main()