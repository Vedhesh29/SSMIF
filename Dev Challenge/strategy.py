import pandas as pd
import numpy as np

def constant_price_threshold_strategy(df, threshold, hold_days):
    """
    Execute constant price threshold strategy
    
    Parameters:
    -----------
    df : pd.DataFrame
        DataFrame with columns: date, open, close, high, low, volume
    threshold : float
        Price threshold to trigger a buy signal
    hold_days : int
        Number of days to hold the position
    """
    trades = []
    trade_id = 0
    entry_price = None
    entry_date = None
    
    for idx, row in df.iterrows():
        current_date = row['date']
        current_price = row['close']
        high_price = row['high']
        
        # Check if currently in a trade
        if entry_date is not None:
            days_held = (current_date - entry_date).days
            
            # Exit trade if hold_days have passed
            if days_held >= hold_days:
                exit_price = current_price
                profit = exit_price - entry_price
                profit_pct = (profit / entry_price) * 100
                
                trades.append({
                    'trade_id': trade_id,
                    'entry_date': entry_date.strftime('%Y-%m-%d'),
                    'entry_price': entry_price,
                    'exit_date': current_date.strftime('%Y-%m-%d'),
                    'exit_price': exit_price,
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'days_held': days_held
                })
                
                # Reset trade tracking
                entry_date = None
                entry_price = None
                trade_id += 1
        
        # Generate buy signal (price breaks above threshold)
        if entry_date is None and high_price > threshold:
            # Enter trade whenever price is above threshold and we're not in a trade
            entry_price = threshold
            entry_date = current_date
    
    # Close any open trades at the end of the period
    if entry_date is not None:
        final_price = df.iloc[-1]['close']
        exit_date = df.iloc[-1]['date']
        profit = final_price - entry_price
        profit_pct = (profit / entry_price) * 100
        days_held = (exit_date - entry_date).days
        
        trades.append({
            'trade_id': trade_id,
            'entry_date': entry_date.strftime('%Y-%m-%d'),
            'entry_price': entry_price,
            'exit_date': exit_date.strftime('%Y-%m-%d'),
            'exit_price': final_price,
            'profit': profit,
            'profit_pct': profit_pct,
            'days_held': days_held
        })
    
    # Calculate metrics
    if len(trades) == 0:
        return create_empty_results()
    
    trades_df = pd.DataFrame(trades)
    
    # Calculate win/loss statistics
    winning_trades = len(trades_df[trades_df['profit'] > 0])
    losing_trades = len(trades_df[trades_df['profit'] < 0])
    win_probability = (winning_trades / len(trades_df)) * 100 if len(trades_df) > 0 else 0
    
    # Calculate profit metrics
    total_profit = trades_df['profit'].sum()
    avg_profit = trades_df['profit'].mean()
    max_profit = trades_df['profit'].max()
    max_loss = trades_df['profit'].min()
    
    # Calculate annualized return
    days_in_period = (df['date'].max() - df['date'].min()).days
    years = days_in_period / 365 if days_in_period > 0 else 1
    initial_capital = 10000
    final_capital = initial_capital + total_profit
    annualized_return = ((final_capital / initial_capital) ** (1 / years) - 1) * 100 if years > 0 else 0
    
    # Calculate max drawdown
    cumulative_profits = np.array([0] + trades_df['profit'].cumsum().tolist())
    running_max = np.maximum.accumulate(cumulative_profits)
    drawdown = (cumulative_profits - running_max) / (running_max + 1e-10)
    max_drawdown = np.min(drawdown) * 100
    
    return {
        'trades': trades,
        'total_trades': len(trades_df),
        'winning_trades': winning_trades,
        'losing_trades': losing_trades,
        'win_probability': win_probability,
        'total_profit': total_profit,
        'avg_profit_per_trade': avg_profit,
        'max_profit': max_profit,
        'max_loss': max_loss,
        'annualized_return': annualized_return,
        'max_drawdown': max_drawdown
    }

def create_empty_results():
    """Return empty results when no trades are executed"""
    return {
        'trades': [],
        'total_trades': 0,
        'winning_trades': 0,
        'losing_trades': 0,
        'win_probability': 0,
        'total_profit': 0,
        'avg_profit_per_trade': 0,
        'max_profit': 0,
        'max_loss': 0,
        'annualized_return': 0,
        'max_drawdown': 0
    }

