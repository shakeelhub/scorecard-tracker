import pymysql

def get_connection():
    return pymysql.connect(
        host='localhost',
        user='root',
        password='Admin@123',
        database='all_data_file',
        cursorclass=pymysql.cursors.DictCursor
    )
