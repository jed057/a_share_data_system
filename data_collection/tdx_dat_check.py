import os
import re
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from database.db_utils import insert_stock_plates, truncate_stock_plate_mapping  # 确保 db_utils 已更新

# Built-in industry code mapping (fallback if incon.dat is missing)
BUILT_IN_MAPPING = {
    'T010101': '煤炭开采', 'T010102': '焦炭加工', 'T010201': '水力发电', 'T010202': '火力发电',
    'T010203': '新型电力', 'T020101': '石油开采', 'T020102': '天然气开采', 'T020103': '石油加工',
    'T030101': '黑色金属矿采选', 'T030102': '有色金属矿采选', 'T040101': '煤炭制造',
    'T040502': '化学原料', 'T050105': '农药', 'T0604': '化学纤维制造', 'T0703': '玻璃',
    'T0706': '家居用品', 'T110101': '饲料', 'T110201': '肉制品', 'T110202': '饮料制造',
    'T1205': '纺织制造', 'T1301': '服装家纺', 'T1001': '银行-国有控股', 'T1002': '银行-股份制',
    '440101': '银行', '430101': '食品饮料', '370301': '化工', '460201': '钢铁',
    '510101': '交通运输', '250202': '农林牧渔', '250101': '种植业', '2503': '林业',
    '3201': '建筑材料', '300202': '家电', '530101': '美容护理',
    'A0101': '种植业', 'A0199': '其他农业', 'A0301': '林业',
}


def find_incon_dat(base_dir=r"D:\new_tdx"):
    """
    Search for incon.dat file in possible locations.
    """
    possible_paths = [
        os.path.join(base_dir, "incon.dat"),
        os.path.join(base_dir, "T0002", "incon.dat"),
        os.path.join(base_dir, "T0002", "hq_cache", "incon.dat"),
    ]
    for path in possible_paths:
        if os.path.exists(path):
            print(f"Found incon.dat: {path}")
            return path
    print("incon.dat not found, using built-in mapping.")
    return None


def parse_incon_dat(file_path):
    """
    Parse incon.dat to build industry code-to-name mapping.
    """
    if not file_path or not os.path.exists(file_path):
        return dict(BUILT_IN_MAPPING)

    code_to_name = {}
    current_section = None
    with open(file_path, "r", encoding="gbk", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("######"):
                continue
            if line.startswith("#"):
                current_section = line[1:]
                continue
            if "|" in line and current_section:
                fields = line.split("|", 1)
                if len(fields) == 2:
                    code = fields[0].strip()
                    name = fields[1].strip()
                    if code:
                        code_to_name[code] = name
    print(f"Parsed {len(code_to_name)} mappings from incon.dat")
    return code_to_name


def parse_tdxzs_cfg(file_path):
    """
    Parse tdxzs.cfg to supplement region/concept/index mappings.
    """
    code_to_name = {}
    if not os.path.exists(file_path):
        print(f"tdxzs.cfg not found: {file_path}")
        return code_to_name

    with open(file_path, "r", encoding="gbk", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("|")
            if len(fields) >= 2:
                name = fields[0].strip()
                code = fields[1].strip()
                if code:
                    code_to_name[code] = name
    print(f"Parsed {len(code_to_name)} mappings from tdxzs.cfg")
    return code_to_name


def parse_tdxhy_cfg(file_path, code_to_name):
    """
    Parse tdxhy.cfg to get stock industry classifications.
    """
    if not os.path.exists(file_path):
        print(f"tdxhy.cfg not found: {file_path}")
        return {}

    market_map = {'0': 'SZ', '1': 'SH', '2': 'BJ'}
    stock_to_industries = defaultdict(list)

    with open(file_path, "r", encoding="gbk", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split("|")
            if len(fields) < 3:
                continue
            market = fields[0].strip()
            code = fields[1].strip().zfill(6)
            full_code = f"{code}.{market_map.get(market, 'UNKNOWN')}"
            plate_codes = [field.strip() for field in fields[2:] if field.strip()]

            for p_code in plate_codes:
                name = code_to_name.get(p_code, f"Unknown({p_code})")
                stock_to_industries[full_code].append(name)

    return stock_to_industries


def parse_infoharbor_block(file_path):
    """
    Parse infoharbor_block.dat, separating concept (#GN_), style (#FG_), and index (#ZS_) plates.
    Returns: {'concept': {...}, 'style': {...}, 'index': {...}}
    """
    block_data = {
        'concept': {},  # #GN_
        'style': {},  # #FG_
        'index': {}  # #ZS_
    }
    current_block = None
    current_type = None
    market_map = {'0': 'SZ', '1': 'SH', '2': 'BJ'}

    if not os.path.exists(file_path):
        print(f"infoharbor_block.dat not found: {file_path}")
        return block_data

    with open(file_path, "r", encoding="gbk", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if line.startswith("#GN_"):
                current_type = 'concept'
                items = line[4:].split(",")
                current_block = items[0]
                block_data['concept'][current_block] = {
                    "数量": int(items[1]) if len(items) > 1 and items[1].isdigit() else None,
                    "代码": items[2] if len(items) > 2 else "",
                    "创建时间": items[3] if len(items) > 3 else "",
                    "更新时间": items[4] if len(items) > 4 else "",
                    "成分股": []
                }
            elif line.startswith("#FG_"):
                current_type = 'style'
                items = line[4:].split(",")
                current_block = items[0]
                block_data['style'][current_block] = {
                    "数量": int(items[1]) if len(items) > 1 and items[1].isdigit() else None,
                    "代码": items[2] if len(items) > 2 else "",
                    "创建时间": items[3] if len(items) > 3 else "",
                    "更新时间": items[4] if len(items) > 4 else "",
                    "成分股": []
                }
            elif line.startswith("#ZS_"):
                current_type = 'index'
                items = line[4:].split(",")
                current_block = items[0]
                block_data['index'][current_block] = {
                    "数量": int(items[1]) if len(items) > 1 and items[1].isdigit() else None,
                    "代码": items[2] if len(items) > 2 else "",
                    "创建时间": items[3] if len(items) > 3 else "",
                    "更新时间": items[4] if len(items) > 4 else "",
                    "成分股": []
                }
            elif current_block and line and current_type:
                matches = re.findall(r'(\d)#(\d{6})', line)
                for market, code in matches:
                    suffix = market_map.get(market)
                    if suffix:
                        block_data[current_type][current_block]["成分股"].append(f"{code}.{suffix}")

    print(f"Parsed from infoharbor_block.dat: {len(block_data['concept'])} concepts, "
          f"{len(block_data['style'])} styles, {len(block_data['index'])} indices")
    return block_data


def aggregate_stock_plates(stock_to_industries, block_data):
    """
    Aggregate all plate information into {stock: {industry: [], concept: [], style: [], index: []}}
    """
    stock_to_plates = defaultdict(lambda: {'industry': [], 'concept': [], 'style': [], 'index': []})

    # Industry plates
    for stock, industries in stock_to_industries.items():
        stock_to_plates[stock]['industry'] = list(set(industries))

    # Concept plates
    for block_name, info in block_data['concept'].items():
        for stock in info['成分股']:
            stock_to_plates[stock]['concept'].append(block_name)

    # Style plates
    for block_name, info in block_data['style'].items():
        for stock in info['成分股']:
            stock_to_plates[stock]['style'].append(block_name)

    # Index plates
    for block_name, info in block_data['index'].items():
        for stock in info['成分股']:
            stock_to_plates[stock]['index'].append(block_name)

    return stock_to_plates


def print_stock_plates(stock_to_plates):
    """
    Print each stock's membership across all plate types (for verification).
    """
    print(f"Total stocks: {len(stock_to_plates)}")
    for i, (stock, plates) in enumerate(sorted(stock_to_plates.items())[:20]):
        print(f"\nStock: {stock}")
        print("  Plates:")
        print("    Industry Plates:")
        for plate in plates['industry']:
            print(f"      - {plate}")
        print("    Concept Plates:")
        for plate in plates['concept']:
            print(f"      - {plate}")
        print("    Style Plates:")
        for plate in plates['style']:
            print(f"      - {plate}")
        print("    Index Plates:")
        for plate in plates['index']:
            print(f"      - {plate}")
        print("-" * 60)
    if len(stock_to_plates) > 20:
        print(f"... Omitted {len(stock_to_plates) - 20} remaining stocks")


def parse_stock_plates(stock_to_plates, block_data):
    """
    Prepare data_list for stock-plate mappings and insert into database.
    Handles deduplication and batching to avoid CardinalityViolation.
    """
    # Prepare data
    data_dict = {}  # key=(stock, plate_name), value=(ts_code, trade_date, plate_type, plate_name)
    current_date = datetime.today().date()

    # Map plate to trade_date from block_data
    plate_to_trade_date = {}
    for plate_type in ['concept', 'style', 'index']:
        for plate_name, info in block_data[plate_type].items():
            update_date_str = info.get('更新时间', '')
            try:
                trade_date = datetime.strptime(update_date_str, '%Y%m%d').date()
            except ValueError:
                trade_date = current_date
            plate_to_trade_date[(plate_type, plate_name)] = trade_date

    # Build data_dict (dedup by (stock, plate_name), overwrite with last seen)
    for stock, plates in stock_to_plates.items():
        # Industry plates (use current date)
        for plate_name in set(plates['industry']):
            key = (stock, plate_name)
            data_dict[key] = (stock, current_date, 'industry', plate_name)

        # Concept plates
        for plate_name in set(plates['concept']):
            trade_date = plate_to_trade_date.get(('concept', plate_name), current_date)
            key = (stock, plate_name)
            data_dict[key] = (stock, current_date, 'concept', plate_name)  # Overwrite if same name different type

        # Style plates
        for plate_name in set(plates['style']):
            trade_date = plate_to_trade_date.get(('style', plate_name), current_date)
            key = (stock, plate_name)
            data_dict[key] = (stock, current_date, 'style', plate_name)

        # Index plates
        for plate_name in set(plates['index']):
            trade_date = plate_to_trade_date.get(('index', plate_name), current_date)
            key = (stock, plate_name)
            data_dict[key] = (stock, current_date, 'index', plate_name)

    data_list = list(data_dict.values())

    # Debug: Check duplicates on primary key (ts_code, plate_name)
    key_counts = Counter([(item[0], item[3]) for item in data_list])
    duplicates = [k for k, v in key_counts.items() if v > 1]
    if duplicates:
        print(f"警告: 检测到 {len(duplicates)} 个重复 (ts_code, plate_name): {duplicates[:5]}")
    else:
        print(f"无重复。总行数: {len(data_list)}")

    truncate_stock_plate_mapping()
    # Batch insert to avoid large single command and CardinalityViolation
    batch_size = 5000
    for i in range(0, len(data_list), batch_size):
        batch = data_list[i:i + batch_size]
        print(f"插入批次 {i // batch_size + 1}: {len(batch)} 行")
        insert_stock_plates(batch)


def block_chk():
    base_dir = r"D:\new_tdx"
    hq_cache_dir = os.path.join(base_dir, "T0002", "hq_cache")

    # Parse incon.dat and tdxzs.cfg
    incon_path = find_incon_dat(base_dir)
    code_to_name = parse_incon_dat(incon_path)

    tdxzs_path = os.path.join(hq_cache_dir, "tdxzs.cfg")
    extra_mapping = parse_tdxzs_cfg(tdxzs_path)
    code_to_name.update(extra_mapping)

    # Parse tdxhy.cfg (industry)
    tdxhy_path = os.path.join(hq_cache_dir, "tdxhy.cfg")
    stock_to_industries = parse_tdxhy_cfg(tdxhy_path, code_to_name)

    # Parse infoharbor_block.dat (concept, style, index)
    block_path = os.path.join(hq_cache_dir, "infoharbor_block.dat")
    block_data = parse_infoharbor_block(block_path)

    # Aggregate
    stock_to_plates = aggregate_stock_plates(stock_to_industries, block_data)

    # Insert into database
    parse_stock_plates(stock_to_plates, block_data)

    # Print for verification (optional, comment out if not needed)
    print_stock_plates(stock_to_plates)


if __name__ == "__main__":
    block_chk()