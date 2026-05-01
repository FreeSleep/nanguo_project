import pymysql
from config import Config

def get_db():
    return pymysql.connect(**Config.db_config) #解包来自config.py的数据库信息并返回数据库链接

def query(sql, args=None, one=False): #查
    conn = get_db()
    cur = conn.cursor(pymysql.cursors.DictCursor) #创建游标工具 DictCursor：返回字典格式
    cur.execute(sql, args or ())
    result = cur.fetchone() if one else cur.fetchall()
    cur.close()
    conn.close()
    return result

def execute(sql, args=None): #增删改
    conn = get_db()
    cur = conn.cursor()
    affected = cur.execute(sql, args or ())
    conn.commit()
    cur.close()
    conn.close()
    return affected