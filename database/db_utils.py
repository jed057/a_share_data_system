import psycopg2
from psycopg2.extras import execute_values
from config.config import config
# 新增：SQLAlchemy engine 支持
from sqlalchemy import create_engine

def get_connection():
    return psycopg2.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        dbname=config.DB_NAME,
        user=config.DB_USER,
        password=config.DB_PASSWORD
    )

def get_sqlalchemy_engine():
    """
    获取 SQLAlchemy engine，用于 pandas read_sql 及推荐的数据库访问方式。
    保持和 psycopg2 配置一致。
    """
    return create_engine(
        f'postgresql+psycopg2://{config.DB_USER}:{config.DB_PASSWORD}@{config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}'
    )

def insert_daily_finances(data_list):
    """
    批量插入或更新 daily_finances 表的数据。
    data_list: list of tuples
      (ts_code, name, trade_date, debt_ratio, holder_num, cash, cashflow_oper, net_profit, limit_up_days, net_profit_ratio, industry_detail, region, listed_days)
    """#        #
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_finances (
        ts_code, name, trade_date, debt_ratio, holder_num, cash, cashflow_oper, net_profit,
        limit_up_days, net_profit_ratio, industry_detail, region, listed_days
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        name = EXCLUDED.name,
        debt_ratio = EXCLUDED.debt_ratio,
        holder_num = EXCLUDED.holder_num,
        cash = EXCLUDED.cash,
        cashflow_oper = EXCLUDED.cashflow_oper,
        net_profit = EXCLUDED.net_profit,
        limit_up_days = EXCLUDED.limit_up_days,
        net_profit_ratio = EXCLUDED.net_profit_ratio,
        industry_detail = EXCLUDED.industry_detail,
        region = EXCLUDED.region,
        listed_days = EXCLUDED.listed_days;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()

def insert_daily_raw_kline_data(data_list):
    """
    批量插入或更新 daily_raw_kline_data 表的数据。
    data_list: list of tuples (ts_code, trade_date, open, high, low, close, vol, amount)
    """
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_raw_kline_data (
        ts_code, trade_date, open, high, low, close, vol, amount
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        vol = EXCLUDED.vol,
        amount = EXCLUDED.amount;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()

def insert_daily_adj_factors(data_list):
    """
    批量插入或更新 daily_adj_factors 表的数据。
    data_list: list of tuples (ts_code, trade_date, adj_factor)
    """
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_adj_factors (
        ts_code, trade_date, adj_factor
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        adj_factor = EXCLUDED.adj_factor;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()

def insert_daily_fundamentals(data_list):
    """
    批量插入或更新 daily_fundamentals 表的数据。
    data_list: list of tuples (ts_code, trade_date, pe_ttm, pb, turnover_rate, total_share, total_mv)
    """
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_fundamentals (
        ts_code, trade_date, pe_ttm, pb, turnover_rate, total_share, total_mv
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        pe_ttm = EXCLUDED.pe_ttm,
        pb = EXCLUDED.pb,
        turnover_rate = EXCLUDED.turnover_rate,
        total_share = EXCLUDED.total_share,
        total_mv = EXCLUDED.total_mv;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()

def insert_daily_hfq_kline_data(data_list):
    """
    批量插入或更新 daily_hfq_kline_data 表的数据。
    data_list: list of tuples (ts_code, trade_date, adj_open, adj_high, adj_low, adj_close, volume, amount)
    """
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_hfq_kline_data (
        ts_code, trade_date, open, high, low, close, vol, amount
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        vol = EXCLUDED.vol,
        amount = EXCLUDED.amount;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()

def insert_foreign_holdings(data_list):
    """
    批量插入或更新 daily_foreign_holdings 表的数据。
    data_list: list of tuples
      (stock_code, trade_date, add_count, minus_count)
    """
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_foreign_holdings (
        ts_code, trade_date, add_count, minus_count
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        add_count = EXCLUDED.add_count,
        minus_count = EXCLUDED.minus_count;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()

def truncate_stock_plate_mapping():
    """
    清空 stock_plate_mapping 表。
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("TRUNCATE TABLE stock_plate_mapping;")
        conn.commit()
        print("成功清空 stock_plate_mapping 表")
    except Exception as e:
        print(f"清空表出错: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

def insert_stock_plates(data_list):
    """
    批量插入或更新 stock_plate_mapping 表的数据。
    清空表后插入。
    data_list: list of tuples (ts_code, trade_date, plate_type, plate_name)
    Note: Table CHECK constraint must include 'region' and 'custom' types:
    ALTER TABLE stock_plate_mapping
    DROP CONSTRAINT stock_plate_mapping_plate_type_check,
    ADD CONSTRAINT stock_plate_mapping_plate_type_check
    CHECK (plate_type::text = ANY (ARRAY['industry'::character varying, 'concept'::character varying, 'style'::character varying, 'index'::character varying, 'region'::character varying, 'custom'::character varying]::text[]));
    """
    if not data_list:
        print("data_list 为空，跳过插入")
        return

    # 插入数据
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO stock_plate_mapping (
        ts_code, trade_date, plate_type, plate_name
    ) VALUES %s
    ON CONFLICT (ts_code, plate_name) DO UPDATE SET
        trade_date = EXCLUDED.trade_date;
    """
    try:
        execute_values(cur, query, data_list)
        conn.commit()
        print(f"成功插入/更新 {len(data_list)} 个 stock-plate 映射")
    except Exception as e:
        print(f"插入出错: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

def insert_daily_key_tech_factors(data_list):
    """
    批量插入或更新 daily_key_tech_factors 表的数据。
    """
    conn = get_connection()
    cur = conn.cursor()
    query = """
    INSERT INTO daily_key_tech_factors (
        ts_code, trade_date,
        ma5, ma10, ma30, ma60, ma120, ma250,
        volume_5, volume_30,
        glue5_pct, glue6_pct,
        hh, ll, h1b, l1b, h2b, l2b, h3b, l3b,
        turnover_90, daily_volatility, volatility_90, turnover_per_volatility_90,
        vah, val, poc,
        vwap, vwap_u1, vwap_l1
    ) VALUES %s
    ON CONFLICT (ts_code, trade_date) DO UPDATE SET
        ma5 = EXCLUDED.ma5,
        ma10 = EXCLUDED.ma10,
        ma30 = EXCLUDED.ma30,
        ma60 = EXCLUDED.ma60,
        ma120 = EXCLUDED.ma120,
        ma250 = EXCLUDED.ma250,
        volume_5 = EXCLUDED.volume_5,
        volume_30 = EXCLUDED.volume_30,
        glue5_pct = EXCLUDED.glue5_pct,
        glue6_pct = EXCLUDED.glue6_pct,
        hh = EXCLUDED.hh,
        ll = EXCLUDED.ll,
        h1b = EXCLUDED.h1b,
        l1b = EXCLUDED.l1b,
        h2b = EXCLUDED.h2b,
        l2b = EXCLUDED.l2b,
        h3b = EXCLUDED.h3b,
        l3b = EXCLUDED.l3b,
        turnover_90 = EXCLUDED.turnover_90,
        daily_volatility = EXCLUDED.daily_volatility,
        volatility_90 = EXCLUDED.volatility_90,
        turnover_per_volatility_90 = EXCLUDED.turnover_per_volatility_90,
        vah = EXCLUDED.vah,
        val = EXCLUDED.val,
        poc = EXCLUDED.poc,
        vwap = EXCLUDED.vwap,
        vwap_u1 = EXCLUDED.vwap_u1,
        vwap_l1 = EXCLUDED.vwap_l1;
    """
    execute_values(cur, query, data_list)
    conn.commit()
    cur.close()
    conn.close()