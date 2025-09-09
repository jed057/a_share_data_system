import re
from datetime import datetime

import pandas as pd
import numpy as np

from data_collection.utils import norm_code_to_tushare
from database.db_utils import insert_daily_finances


def safe_float(val):
    """将带单位的数值或百分号转换为float，无法转换返回0"""
    if pd.isna(val):
        return 0.0
    s = str(val).replace(',', '').replace(' ', '')
    s = s.replace('亿', 'e8').replace('万', 'e4')
    s = re.sub(r'㈡|--|—', '', s)
    try:
        if s.endswith('%'):
            return float(s.rstrip('%'))  # 直接去掉百分号
        if 'e' in s:
            return float(eval(s))
        return float(s)
    except Exception:
        return 0.0



def parse_tdx_xls(file_path):
    # 1. 从文件名提取日期 (YYYYMMDD)
    match = re.search(r'(\d{8})', file_path)
    if not match:
        raise ValueError("文件名未包含日期 (YYYYMMDD)")
    trade_date = pd.to_datetime(match.group(1)).date()

    # 2. 自动识别分隔符，并读取
    with open(file_path, 'r', encoding='gbk') as f:
        content = f.read(2048)
    sep = '\t' if '\t' in content else ','

    # 3. 读取数据
    df = pd.read_csv(file_path, sep=sep, encoding='gbk', dtype=str)

    # 去掉注脚行（第一列包含“数据来源”的行）
    df = df[~df.iloc[:, 0].astype(str).str.contains('数据来源')]

    # ts_code 字段清洗
    def clean_ts_code(val):
        if pd.isna(val):
            return None
        s = str(val).strip()
        match = re.match(r'=?["\']?(\d{6})["\']?', s)
        if match:
            code = match.group(1).zfill(6)
            return norm_code_to_tushare(code)
        return re.sub(r'\D', '', s).zfill(6) if s.isdigit() else None



    # 4. 字段映射与兼容不同导出列名
    col_map = {
        '代码': 'ts_code',
        '名称': 'name',
        '资产负债率': 'debt_ratio',
        '资产负债率%': 'debt_ratio',
        '股东人数': 'holder_num',
        '货币资金': 'cash',
        '货币资金(亿)': 'cash',
        '经营现金流': 'cashflow_oper',
        '经营现金流(亿)': 'cashflow_oper',
        '净利润': 'net_profit',
        '净利润(亿)': 'net_profit',
        '年涨停天数': 'limit_up_days',
        '年涨停天': 'limit_up_days',
        '净利润率': 'net_profit_ratio',
        '净利润率%': 'net_profit_ratio',
        # 新增字段
        '细分行业': 'industry_detail',
        '地区': 'region',
        '上市日期': 'list_date',
    }

    # 5. 找到实际列
    actual_cols = {}
    for src, tgt in col_map.items():
        if src in df.columns:
            actual_cols[tgt] = src
    required = [
        'ts_code', 'debt_ratio', 'holder_num', 'cash', 'cashflow_oper', 'net_profit',
        'limit_up_days', 'net_profit_ratio', 'industry_detail', 'region', 'list_date'
    ]
    lost = [key for key in required if key not in actual_cols]
    if lost:
        raise ValueError(f"缺少字段: {lost}")

    # 6. 提取、转换
    out = pd.DataFrame()
    out['ts_code'] = df[actual_cols['ts_code']].map(clean_ts_code)
    out['trade_date'] = trade_date
    out['name'] = df[actual_cols['name']].str.strip()
    out['debt_ratio'] = df[actual_cols['debt_ratio']].map(safe_float)
    out['holder_num'] = df[actual_cols['holder_num']].map(safe_float)
    out['cash'] = df[actual_cols['cash']].map(safe_float)
    out['cashflow_oper'] = df[actual_cols['cashflow_oper']].map(safe_float)
    out['net_profit'] = df[actual_cols['net_profit']].map(safe_float)
    out['limit_up_days'] = df[actual_cols['limit_up_days']].map(safe_float)
    out['net_profit_ratio'] = df[actual_cols['net_profit_ratio']].map(safe_float)
    out['industry_detail'] = df[actual_cols['industry_detail']].astype(str).str.strip()
    out['region'] = df[actual_cols['region']].astype(str).str.strip()

    # 上市日期格式为YYYYMMDD，需转为date
    def parse_yyyymmdd(val):
        try:
            if pd.isna(val):
                return pd.NaT
            return datetime.strptime(str(val), '%Y%m%d').date()
        except Exception:
            return pd.NaT

    out['list_date'] = df[actual_cols['list_date']].map(parse_yyyymmdd)

    # 计算上市天数
    out['listed_days'] = (out['trade_date'] - out['list_date']).apply(lambda x: x.days if pd.notnull(x) else -1)
    out['listed_days'] += 1
    # 打印上市天数为 None 的股票代码
    none_listed_days = out[out['listed_days'].isnull()]
    if not none_listed_days.empty:
        print("上市天数为None的股票代码如下：")
        print(none_listed_days[['ts_code', 'list_date']])

    out = out[~out['ts_code'].isna()]

    # 只保留需要入库的字段
    out = out[[
        'ts_code', 'name', 'trade_date', 'debt_ratio', 'holder_num', 'cash', 'cashflow_oper',
        'net_profit', 'limit_up_days', 'net_profit_ratio', 'industry_detail', 'region', 'listed_days'
    ]]
    #
    # 7. 转为tuple、可插入数据库
    data_list = out.to_records(index=False).tolist()
    print(f"Parsed {len(data_list)} records from {file_path}")
    #for row in data_list:
    #    print(row)
    # insert_daily_finances(data_list)  # 实际写库时使用
    data_list = out.to_records(index=False).tolist()
    insert_daily_finances(data_list)
# 示例调用
# parse_tdx_xls('C:/自选股20250907.xls')