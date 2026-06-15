import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

# Define credentials
DB_USER = "postgres"
DB_PASS = "root123"
DB_HOST = "localhost"
DB_PORT = "5433"
NEW_DB_NAME = "ai_learning_system"

def create_database():
    try:
        # Connect to default 'postgres' database to create the new one
        conn = psycopg2.connect(
            user=DB_USER,
            password=DB_PASS,
            host=DB_HOST,
            port=DB_PORT,
            dbname="postgres"
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()

        # Check if database exists
        cur.execute(f"SELECT 1 FROM pg_catalog.pg_database WHERE datname = '{NEW_DB_NAME}'")
        exists = cur.fetchone()

        if not exists:
            print(f"Creating database '{NEW_DB_NAME}'...")
            cur.execute(f"CREATE DATABASE {NEW_DB_NAME}")
            print(f"Database '{NEW_DB_NAME}' created successfully!")
        else:
            print(f"Database '{NEW_DB_NAME}' already exists.")

        cur.close()
        conn.close()
        return True

    except Exception as e:
        print(f"Error creating database: {e}")
        return False

if __name__ == "__main__":
    create_database()
