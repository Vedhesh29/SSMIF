#Fetches finance data and stores in database

import yfinance as yf
import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime
import sys
import pandas as pd

DB_HOST = 'hopper.proxy.rlwy.net'
DB_NAME = 'railway'
DB_PORT = '55611'
DB_USER = 'postgres'
DB_PASSWORD = 'bWpWAcnhQNGLCdmQBFZtwwSSgFnBpYCu'

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )

def ingest_data(ticker, start_date, end_date):
    print(f"Fetching {ticker} data from {start_date} to {end_date}")

    data = yf.download(ticker, start=start_date, end=end_date)
    
    if data.empty:
        print(f"No data found for {ticker}")
        return 
    
    conn = get_db_connection()
    cur = conn.cursor()

    data_to_insert = []

    for date, row in data.iterrows():
        data_to_insert.append((
            ticker,
            date.date(),
            float(row["Open"]),
            float(row["High"]),
            float(row["Low"]),
            float(row["Close"]),
            int(row["Volume"])
        ))



    sql_query = "INSERT INTO price_data (symbol, date, open, high, low, close, volume) VALUES %s"

    try:
        execute_values(cur, sql_query, data_to_insert)
        conn.commit()
        print(f"Inserted {len(data_to_insert)} lines for {ticker}")

        return True
    except Exception as e:
        print(f"Error inserting data: {e}")
        conn.rollback()

        return False
    finally:
        cur.close()
        conn.close()

