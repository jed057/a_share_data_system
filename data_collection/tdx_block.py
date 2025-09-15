import re
from datetime import datetime, timedelta


def read_gn_block(file_path=r"C:\new_tdx\T0002\hq_cache\infoharbor_block.dat"):
    """
    解析通达信概念板块文件，返回每个板块的元信息和成分股。
    返回结构：
    {
        板块名称1: {
            "数量": int,
            "代码": str,
            "创建时间": str,
            "更新时间": str,
            "成分股": [code1, code2, ...]
        },
        ...
    }
    """
    block_data = {}
    current_block = None
    market_map = {'0': 'SZ', '1': 'SH', '2': 'BJ'}

    with open(file_path, "r", encoding="gbk", errors="ignore") as f:
        for line in f:
            # 打印原始行数据（去除末尾换行符）
            print(line.rstrip())

            line = line.strip()
            if line.startswith("#GN_") or line.startswith("#FG_") or line.startswith("#ZS_"):
                items = line[4:].split(",")
                current_block = items[0]
                block_data[current_block] = {
                    "数量": int(items[1]) if items[1].isdigit() else None,
                    "代码": items[2],
                    "创建时间": items[3],
                    "更新时间": items[4],
                    "成分股": []
                }
            elif current_block and line:
                matches = re.findall(r'(\d)#(\d{6})', line)
                for market, code in matches:
                    suffix = market_map.get(market)
                    if suffix:
                        block_data[current_block]["成分股"].append(f"{code}.{suffix}")
    return block_data


def filter_recent_blocks(block_data, days=1):
    """
    过滤出最近days天内新增的概念板块
    """
    recent_blocks = {}
    today = datetime.today()
    threshold_date = today - timedelta(days=days)

    for block_name, info in block_data.items():
        try:
            creation_date = datetime.strptime(info['创建时间'], '%Y%m%d')
            if creation_date >= threshold_date:
                recent_blocks[block_name] = info
        except ValueError:
            continue  # Skip any blocks where the date format is invalid or missing
    return recent_blocks


def get_blocks():
    file_path = r"D:\new_tdx\T0002\hq_cache\infoharbor_block.dat"  # 请替换为实际路径
    block_data = read_gn_block(file_path)

    for block_name, info in block_data.items():
        print(f"板块名称: {block_name}")
        print(f"  成分股数量: {info['数量']}")
        print(f"  板块代码: {info['代码']}")
        print(f"  创建日期: {info['创建时间']}")
        print(f"  更新日期: {info['更新时间']}")
        print(f"  成分股示例: {info['成分股'][:1000]}")  # 只打印前10只成分股以节省空间
        print("-" * 60)

    # 最近60天新增的概念板块
    data = filter_recent_blocks(block_data, days=60)
    print("最近60日新增的概念板块,信息如下: ")
    for block_name, info in data.items():
        print(f"板块名称: {block_name}")
        print(f"  板块代码: {info['代码']}")
        print(f"  创建日期: {info['创建时间']}")