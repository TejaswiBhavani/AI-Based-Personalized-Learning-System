import psycopg2

DB_USER = "postgres"
DB_PASS = "root123"
DB_HOST = "localhost"
DB_PORT = "5433"
DB_NAME = "ai_learning_system"

def check_tables():
    try:
        conn = psycopg2.connect(
            user=DB_USER,
            password=DB_PASS,
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME
        )
        cur = conn.cursor()
        
        cur.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
        """)
        
        tables = cur.fetchall()
        print("Tables in database:", [t[0] for t in tables])
        
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error connecting: {e}")

if __name__ == "__main__":
    check_tables()
