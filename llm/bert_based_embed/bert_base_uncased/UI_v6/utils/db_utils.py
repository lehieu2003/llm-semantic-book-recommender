import psycopg
from flask import current_app # Use current_app to access config

def get_db_conn():
    try:
        return psycopg.connect(
            host=current_app.config['DB_HOST'],
            dbname=current_app.config['DB_NAME'],
            user=current_app.config['DB_USER'],
            password=current_app.config['DB_PASS'],
            port=current_app.config['DB_PORT']
        )
    except Exception as e:
        print(f"❌ Error connecting to DB: {e}")
        return None
