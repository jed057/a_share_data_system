def norm_code_to_tushare(code: str, default_exchange: str = None) -> str:
    if code.startswith('6'):
        return f"{code}.SH"
    elif code.startswith(('0', '3')):
        return f"{code}.SZ"
    elif code.startswith(('4', '8', '9')):
        return f"{code}.BJ"
    elif default_exchange:
        return f"{code}.{default_exchange}"
    else:
        return code