import requests
import pandas as pd
import time
import json

from data_collection.utils import norm_code_to_tushare
from database.db_utils import insert_foreign_holdings


# 机构代码和名称
INST_GROUP = {
    "GS_INT":       ("10071181", "高盛国际-自有资金"),
    "GS":           ("10429689", "高盛公司"),
    "MORGAN_STANLEY":("10000303290", "摩根士丹利"),
    "UBS_AG":       ("10047572", "瑞士银行"),
    "JP_MORGAN":    ("10137791", "摩根大通-自有资金"),
    "BARCLAYS":     ("10059032", "巴克莱银行"),
    "HSBC":         ("10008353", "香港上海汇丰银行"),
    "HKSCC":        ("10671586", "香港中央结算有限公司"),
    "MERRILL":      ("10065338", "美林国际"),
    "SICAV":        ("10095865", "瑞银卢森堡"),
    "MAM":          ("10383407", "澳门金管局"),
    "CITIC_HK":     ("10000120246","中信证券资产管理(香港)"),
    "KIA":          ("10199707","科威特投资局"),
    "GTJA":         ("10194749","中信证券资产管理(香港)"),
    "BJSS":         ("10000004939","瑞士嘉盛银行"),
    "ADIA":         ("10122817","阿布达比投资局"),
    "HUATAI":       ("10088552","华泰金融控股(香港)有限公司"),
    "BNPP":         ("10906517","法国巴黎银行"),
    "CICCHKAM":     ("10116417","中国国际金融香港资产管理"),
    "LIBRARY":      ("10000080136","文渊资本")
}

# 东方财富API（最新日期和次新日期的筛选，第一页数据即可）
API_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"


def parse_jsonp(jsonp_str):
    """从jsonp字符串提取json对象（更稳健）"""
    start = jsonp_str.find('(')
    end = jsonp_str.rfind(')')
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Invalid JSONP format")
    json_str = jsonp_str[start+1:end]
    return json.loads(json_str)

def get_inst_data(inst_code):
    """请求并返回机构数据"""
    params = {
        "sortColumns": "END_DATE,HOLDNUM_CHANGE_TYPE",
        "sortTypes": "-1,1",
        "pageSize": 50,
        "pageNumber": 1,
        "columns": "ALL",
        "source": "WEB",
        "client": "WEB",
        # 关键修正：日期部分加单引号
        "filter": f'(COOPERATION_HOLDER_MARK="{inst_code}")(END_DATE>=\'2015-03-31\')',
        "reportName": "RPT_COOPFREEHOLDERS_ANALYSIS",
        "callback": "jQuery112305194406990815919_1757379142218"
    }
    resp = requests.get(API_URL, params=params, timeout=10)
    if resp.status_code != 200:
        raise Exception(f"API request failed for inst {inst_code}")
    return parse_jsonp(resp.text)

def extract_codes(seab_join_str):
    """从SEAB_JOIN字段提取股票代码，格式:'002107|沃华医药,600257|大湖股份'"""
    return [norm_code_to_tushare(item.split('|')[0]) for item in seab_join_str.split(',') if item]

def get_lists(data):
    """根据机构data条目，返回list0, list1, list_exit, list_minus, list_add"""
    # 按END_DATE降序排序
    entries = sorted(data, key=lambda x: x['END_DATE'], reverse=True)
    # 最新和次新日期
    end_dates = sorted({e['END_DATE'] for e in entries}, reverse=True)
    latest_date = end_dates[0] if end_dates else None
    second_latest_date = end_dates[1] if len(end_dates) > 1 else None

    # LIST0：最新日期且HOLDNUM_CHANGE_TYPE=001
    list0 = []
    for e in entries:
        if e['END_DATE'] == latest_date and e['HOLDNUM_CHANGE_TYPE'] == '001':
            list0 += extract_codes(e['SEAB_JOIN'])
    list0 = set(list0)

    # LIST1：次新日期且HOLDNUM_CHANGE_TYPE=001
    list1 = []
    for e in entries:
        if e['END_DATE'] == second_latest_date and e['HOLDNUM_CHANGE_TYPE'] == '001':
            list1 += extract_codes(e['SEAB_JOIN'])
    list1 = set(list1)

    # LIST_EXIT: 在LIST1有但LIST0没有
    list_exit = list1 - list0

    # LIST_MINUS：最新日期且HOLDNUM_CHANGE_TYPE=004
    list_minus = set()
    for e in entries:
        if e['END_DATE'] == latest_date and e['HOLDNUM_CHANGE_TYPE'] == '004':
            list_minus |= set(extract_codes(e['SEAB_JOIN']))
    # 合并退出股票
    list_minus |= list_exit

    # LIST_ADD：最新日期且HOLDNUM_CHANGE_TYPE=002或003
    list_add = set()
    for e in entries:
        if e['END_DATE'] == latest_date and e['HOLDNUM_CHANGE_TYPE'] in ('002', '003'):
            list_add |= set(extract_codes(e['SEAB_JOIN']))

    return list_add, list_minus

def query_and_stats(date):
    # 所有机构的增仓和减仓股票
    stock_add_dict = dict()   # 股票代码:出现机构集合
    stock_minus_dict = dict() # 股票代码:出现机构集合

    for inst_name, (inst_code, inst_cn) in INST_GROUP.items():
        print(f"查询机构: {inst_cn} ({inst_code}) ...")
        try:
            data = get_inst_data(inst_code)
        except Exception as e:
            print(f"机构 {inst_cn} 数据获取失败: {e}")
            return
        if not data['success']:
            print(f"机构 {inst_cn} 数据获取失败: {data.get('message')}")
            return
        entries = data['result']['data']
        # 处理
        list_add, list_minus = get_lists(entries)

        # 统计
        for code in list_add:
            stock_add_dict.setdefault(code, set()).add(inst_cn)
        for code in list_minus:
            stock_minus_dict.setdefault(code, set()).add(inst_cn)

        time.sleep(1)  # 延迟防止限流

    # 合并所有股票
    all_codes = set(stock_add_dict.keys()) | set(stock_minus_dict.keys())
    rows = []
    for code in sorted(all_codes):
        rows.append({
            "股票代码": code,
            "最新更新日期": date,
            "外资机构增仓家数": len(stock_add_dict.get(code, set())),
            "外资机构减仓家数": len(stock_minus_dict.get(code, set()))
        })

    df = pd.DataFrame(rows)
    print(df)

    data_list = [
        (row['股票代码'], row['最新更新日期'], row['外资机构增仓家数'], row['外资机构减仓家数'])
        for _, row in df.iterrows()
    ]
    insert_foreign_holdings(data_list)

    return df

