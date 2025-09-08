import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = os.getenv('DB_PORT', '5432')
    DB_NAME = os.getenv('DB_NAME', 'my_db')
    DB_USER = os.getenv('DB_USER', 'postgres')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '123456')
    TUSHARE_TOKEN = os.getenv('TUSHARE_TOKEN', '1effeb76f95273c0547e25757c4e79667e5d5ce62c6d862a5ed949a9')

config = Config()