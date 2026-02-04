import os
import django
import psycopg2

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'payment_gateway.settings')
django.setup()

from django.conf import settings

def setup_database():
    # Read SQL schema
    with open('payments/sql/schema.sql', 'r') as f:
        sql = f.read()
    
    # Connect and execute
    db_settings = settings.DATABASES['default']
    conn = psycopg2.connect(
        dbname=db_settings['NAME'],
        user=db_settings['USER'],
        password=db_settings['PASSWORD'],
        host=db_settings['HOST'],
        port=db_settings['PORT']
    )
    
    cursor = conn.cursor()
    cursor.execute(sql)
    conn.commit()
    cursor.close()
    conn.close()
    
    print("db tables created!")

if __name__ == '__main__':
    setup_database()