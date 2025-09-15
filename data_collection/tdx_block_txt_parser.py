import os
from collections import defaultdict, Counter
from datetime import datetime

from data_collection.utils import norm_code_to_tushare
from database.db_utils import insert_stock_plates, truncate_stock_plate_mapping


def parse_block_txt(file_path, plate_type):
    """
    Parse a single block txt file and return list of (ts_code, trade_date, plate_type, plate_name).
    file_path: Path to txt file (e.g., '地区板块.txt').
    plate_type: Type of plate (e.g., 'region', 'concept').
    Skips codes that cannot be converted to Tushare format without logging.
    """
    data_list = []
    current_date = datetime.today().date()

    if not os.path.exists(file_path):
        print(f"文件未找到: {file_path}")
        return data_list

    with open(file_path, 'r', encoding='gbk', errors='ignore') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            fields = line.split(',')
            if len(fields) < 3:
                continue
            plate_name = fields[1].strip()
            stock_code = fields[2].strip()
            ts_code = norm_code_to_tushare(stock_code)
            if ts_code != stock_code:  # Successfully converted
                data_list.append((ts_code, current_date, plate_type, plate_name))

    print(f"从 {file_path} 解析 {len(data_list)} 条记录")
    return data_list


def aggregate_stock_plates(data_dir):
    """
    Aggregate data from all block txt files into a unified data_list.
    data_dir: Path to T0002/export directory.
    Returns: list of (ts_code, trade_date, plate_type, plate_name)
    """
    file_to_plate_type = {
        '地区板块.txt': 'region',
        '风格板块.txt': 'style',
        '概念板块.txt': 'concept',
        '行业板块.txt': 'industry',
        '指数板块.txt': 'index',
        '自定义板块.txt': 'custom'
    }

    data_dict = {}  # key=(ts_code, plate_name), value=(ts_code, trade_date, plate_type, plate_name)

    for file_name, plate_type in file_to_plate_type.items():
        file_path = os.path.join(data_dir, file_name)
        file_data = parse_block_txt(file_path, plate_type)
        for item in file_data:
            ts_code, _, _, plate_name = item
            key = (ts_code, plate_name)
            data_dict[key] = item  # Overwrite if duplicate (last seen wins)

    data_list = list(data_dict.values())

    # Debug: Check duplicates on primary key (ts_code, plate_name)
    key_counts = Counter([(item[0], item[3]) for item in data_list])
    duplicates = [k for k, v in key_counts.items() if v > 1]
    if duplicates:
        print(f"警告: 检测到 {len(duplicates)} 个重复 (ts_code, plate_name): {duplicates[:5]}")
    else:
        print(f"无重复。总行数: {len(data_list)}")

    return data_list


def print_stock_plates(data_list):
    """
    Print stock-to-plate mappings for verification (first 20 stocks).
    """
    # Aggregate for printing
    stock_to_plates = defaultdict(
        lambda: {'industry': [], 'concept': [], 'style': [], 'index': [], 'region': [], 'custom': []})
    for ts_code, _, plate_type, plate_name in data_list:
        stock_to_plates[ts_code][plate_type].append(plate_name)

    print(f"Total stocks: {len(stock_to_plates)}")
    for i, (stock, plates) in enumerate(sorted(stock_to_plates.items())[:20]):
        print(f"\nStock: {stock}")
        print("  Plates:")
        for p_type in ['industry', 'concept', 'style', 'index', 'region', 'custom']:
            print(f"    {p_type.capitalize()} Plates:")
            for plate in plates[p_type]:
                print(f"      - {plate}")
        print("-" * 60)
    if len(stock_to_plates) > 20:
        print(f"... Omitted {len(stock_to_plates) - 20} remaining stocks")


def parse_and_insert_blocks():
    """
    Main function to parse all block txt files and insert into stock_plate_mapping.
    """
    base_dir = r"D:\new_tdx"
    data_dir = os.path.join(base_dir, "T0002", "export")

    # Aggregate data from all files
    data_list = aggregate_stock_plates(data_dir)
    # 清空表
    truncate_stock_plate_mapping()
    # Batch insert
    batch_size = 5000
    for i in range(0, len(data_list), batch_size):
        batch = data_list[i:i + batch_size]
        print(f"插入批次 {i // batch_size + 1}: {len(batch)} 行")
        insert_stock_plates(batch)

    # Print for verification
    print_stock_plates(data_list)


if __name__ == "__main__":
    parse_and_insert_blocks()