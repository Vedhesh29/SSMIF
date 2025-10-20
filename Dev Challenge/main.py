from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
from sqlalchemy import create_engine
from datetime import datetime
import uuid
import psycopg2
from psycopg2.extras import execute_values
import time

from ingester import ingest_data
from strategy import constant_price_threshold_strategy

app = FastAPI()

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_HOST = 'hopper.proxy.rlwy.net'
DB_NAME = 'railway'
DB_PORT = '55611'
DB_USER = 'postgres'
DB_PASSWORD = 'bWpWAcnhQNGLCdmQBFZtwwSSgFnBpYCu'

# Pydantic model for request validation
class BacktestRequest(BaseModel):
    ticker: str
    start_date: str
    end_date: str
    threshold: float
    hold_days: int

def get_db_engine():
    connection_url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(connection_url)

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )

def fetch_price_data(ticker, start_date, end_date):
    """Fetch from database, ingest if missing"""
    try:
        engine = get_db_engine()
        query = """
            SELECT date, open, close, high, low, volume 
            FROM price_data 
            WHERE symbol = %s AND date >= %s AND date <= %s
            ORDER BY date ASC
        """
        df = pd.read_sql(query, engine, params=(ticker.upper(), start_date, end_date))

        
        # If no data, fetch from yfinance
        if df.empty:

            print(f"No data found, ingesting {ticker}...")
            success = ingest_data(ticker, start_date, end_date)
            if not success:
                raise Exception(f"Failed to ingest data for {ticker}")
                      
            # Retry query after ingestion
            df = pd.read_sql(query, engine, params=(ticker.upper(), start_date, end_date))
            
            # If still empty after retry, try one more time
            if df.empty:
                print(f"Data still empty after ingestion, retrying...")
                time.sleep(1)
                df = pd.read_sql(query, engine, params=(ticker.upper(), start_date, end_date))
        
        if df.empty:
            raise Exception(f"No data available for {ticker} after multiple attempts")
        
        df['date'] = pd.to_datetime(df['date'])
        return df.sort_values('date').reset_index(drop=True)
    
    except Exception as e:
        print(f"Error fetching price data: {e}")
        raise

def save_backtest_results(backtest_id, ticker, start_date, end_date, threshold, hold_days, results):
    """Save backtest results and trades to database"""
    conn = get_db_connection()
    cur = conn.cursor()
    
    try:
        # Save backtest summary
        backtest_query = """
            INSERT INTO backtest 
            (backtest_id, "ticker ", "start_date ", end_date, "threshold ", "hold_days ",
             total_trades, "winning_trades ", "losing_trades ", "win_probability ",
             "total_profit ", "avg_profit_per_trade ", "max_profit ", "max_loss ",
             "annualized_return ", "max_drawdown ")
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        print(f"Executing query with params: backtest_id={backtest_id}, ticker={ticker}")
        
        cur.execute(backtest_query, (
            str(backtest_id), 
            str(ticker.upper()), 
            str(start_date), 
            str(end_date), 
            float(threshold), 
            int(hold_days),
            int(results['total_trades']), 
            int(results['winning_trades']), 
            int(results['losing_trades']),
            float(results['win_probability']), 
            float(results['total_profit']), 
            float(results['avg_profit_per_trade']),
            float(results['max_profit']), 
            float(results['max_loss']), 
            float(results['annualized_return']),
            float(results['max_drawdown'])
        ))
        
        # Save individual trades
        if results['trades']:
            trades_data = []
            for trade in results['trades']:
                trades_data.append((
                    str(backtest_id),
                    str(ticker.upper()),
                    str(trade['entry_date']),
                    float(trade['entry_price']),
                    str(trade['exit_date']),
                    float(trade['exit_price']),
                    float(trade['profit']),
                    float(trade['profit_pct']),
                    int(trade['days_held'])
                ))
            
            trades_query = """
                INSERT INTO trades 
                (backtest_id, symbol, entry_date, entry_price, exit_date, exit_price,
                 profit, profit_pct, days_held)
                VALUES %s
            """
            print(f"Inserting {len(trades_data)} trades")
            execute_values(cur, trades_query, trades_data)
        
        conn.commit()
        print(f"Saved backtest {backtest_id}")
        
    except Exception as e:
        print(f"Error saving results: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

@app.post("/backtest")
async def run_backtest(request: BacktestRequest):
    """Run backtest with user parameters"""
    try:
        print(f"Received backtest request: {request}")
        
        ticker = request.ticker
        start_date = request.start_date
        end_date = request.end_date
        threshold = request.threshold
        hold_days = request.hold_days
        
        # Validate inputs
        if not ticker or len(ticker) == 0:
            raise HTTPException(status_code=400, detail="Ticker is required")
        if threshold <= 0:
            raise HTTPException(status_code=400, detail="Threshold must be positive")
        if hold_days <= 0:
            raise HTTPException(status_code=400, detail="Hold days must be positive")
        
        # Fetch price data (ingests if needed)
        print(f"Fetching price data for {ticker}...")
        df = fetch_price_data(ticker, start_date, end_date)
        
        if df.empty:
            raise HTTPException(status_code=400, detail="No price data available")
        
        print(f"Got {len(df)} rows of data")
        
        # Run strategy
        print(f"Running strategy with threshold={threshold}, hold_days={hold_days}")
        results = constant_price_threshold_strategy(df, threshold, hold_days)
        
        # Save results
        backtest_id = str(uuid.uuid4())
        print(f"Saving results with backtest_id={backtest_id}")
        save_backtest_results(backtest_id, ticker, start_date, end_date, threshold, hold_days, results)
        
        return {
            "backtest_id": backtest_id,
            "ticker": ticker,
            "start_date": start_date,
            "end_date": end_date,
            "parameters": {
                "threshold": threshold,
                "hold_days": hold_days
            },
            "results": results
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"Backtest error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/backtest/{backtest_id}")
async def get_backtest(backtest_id: str):
    """Retrieve previous backtest results"""
    try:
        engine = get_db_engine()
        
        # Get summary (using quoted column names due to trailing spaces)
        summary_df = pd.read_sql(
            """SELECT id, backtest_id, "ticker ", "start_date ", end_date, "threshold ", "hold_days ",
                     total_trades, "winning_trades ", "losing_trades ", "win_probability ",
                     "total_profit ", "avg_profit_per_trade ", "max_profit ", "max_loss ",
                     "annualized_return ", "max_drawdown "
               FROM backtest WHERE backtest_id = %s""",
            engine,
            params=(backtest_id,)
        )
        
        if summary_df.empty:
            raise HTTPException(status_code=404, detail="Backtest not found")
        
        # Get trades
        trades_df = pd.read_sql(
            "SELECT * FROM trades WHERE backtest_id = %s ORDER BY entry_date",
            engine,
            params=(backtest_id,)
        )
        
        return {
            "summary": summary_df.to_dict(orient='records')[0],
            "trades": trades_df.to_dict(orient='records')
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)