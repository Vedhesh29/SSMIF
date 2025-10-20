Trading Strategy: Constant Price Threshold 

When a stock breaks above a set threshold value, a buy signal is generated and is held for 5 days. When it breaks below the threshold value, it will sell. 


How to run the project:
1. Open folder in Visual Studio Code
2. If not installed, install Live Server extension on VS Code
3. Navigate to index.html file and hit the "Go Live" button on the bottom right corner.
4. Next open a new terminal in VS Code. In the top left, click "Terminal" button and click "New Terminal"
5. In this new terminal, run this command word for word: "uvicorn main:app --reload --host 0.0.0.0 --port 8000"
6. The website should now be visible and have all the five fields filled with data. 
7. Feel free to pick another ticker, start and end dates, price threshold or hold days.     
8. After filling in the data fields, click "Run Backtest" button. 
9. If date ranges are large, running backtests will take a copule of seconds. 
10. After loading, you should be able to see the metrics and the trades made!


