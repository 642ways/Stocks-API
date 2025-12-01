from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import yfinance as yf
from datetime import datetime

app = FastAPI(
    title="IDX Stock Market API",
    description="API for Indonesian Stock Exchange (IDX) market data",
    version="1.0.0"
)

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def format_idx_ticker(ticker: str) -> str:
    ticker = ticker.upper().strip()
    if not ticker.endswith('.JK'):
        ticker = f"{ticker}.JK"
    return ticker

class StockData(BaseModel):
    ticker: str
    name: str
    current_price: float
    market_cap: Optional[float]
    currency: str
    last_updated: str

class MultipleStocksRequest(BaseModel):
    tickers: List[str]

class MultipleStocksResponse(BaseModel):
    data: List[StockData]
    errors: List[dict]

@app.get("/")
def root():
    return {
        "message": "IDX Stock Market API",
        "endpoints": {
            "GET /stock/{ticker}": "Get single stock data",
            "POST /stocks": "Get multiple stocks data",
            "GET /stock/{ticker}/history": "Get historical data",
            "GET /health": "Health check"
        }
    }

@app.get("/health")
def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.get("/stock/{ticker}", response_model=StockData)
def get_stock(ticker: str):
    """
    Get market data for a single stock
    
    Example: /stock/BBRI or /stock/BBRI.JK
    """
    try:
        formatted_ticker = format_idx_ticker(ticker)
        stock = yf.Ticker(formatted_ticker)
        info = stock.info
        
        current_price = (
            info.get('currentPrice') or 
            info.get('regularMarketPrice') or 
            info.get('previousClose')
        )
        
        if current_price is None:
            raise HTTPException(
                status_code=404, 
                detail=f"Could not fetch price for {ticker}. Ticker may not exist."
            )
        
        return StockData(
            ticker=ticker.upper(),
            name=info.get('longName') or info.get('shortName') or ticker.upper(),
            current_price=current_price,
            market_cap=info.get('marketCap'),
            currency=info.get('currency', 'IDR'),
            last_updated=datetime.now().isoformat()
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching data for {ticker}: {str(e)}"
        )

@app.post("/stocks", response_model=MultipleStocksResponse)
def get_multiple_stocks(request: MultipleStocksRequest):
    """
    Get market data for multiple stocks at once
    
    Example body:
    {
        "tickers": ["BBRI", "BBCA", "TLKM", "ASII"]
    }
    """
    data = []
    errors = []
    
    for ticker in request.tickers:
        try:
            formatted_ticker = format_idx_ticker(ticker)
            stock = yf.Ticker(formatted_ticker)
            info = stock.info
            
            current_price = (
                info.get('currentPrice') or 
                info.get('regularMarketPrice') or 
                info.get('previousClose')
            )
            
            if current_price is None:
                errors.append({
                    "ticker": ticker,
                    "error": "Could not fetch price"
                })
                continue
            
            data.append(StockData(
                ticker=ticker.upper(),
                name=info.get('longName') or info.get('shortName') or ticker.upper(),
                current_price=current_price,
                market_cap=info.get('marketCap'),
                currency=info.get('currency', 'IDR'),
                last_updated=datetime.now().isoformat()
            ))
        
        except Exception as e:
            errors.append({
                "ticker": ticker,
                "error": str(e)
            })
    
    return MultipleStocksResponse(data=data, errors=errors)

@app.get("/stock/{ticker}/history")
def get_stock_history(ticker: str, period: str = "1mo"):
    """
    Get historical price data
    
    period options: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max
    Example: /stock/BBRI/history?period=1mo
    """
    try:
        formatted_ticker = format_idx_ticker(ticker)
        stock = yf.Ticker(formatted_ticker)
        hist = stock.history(period=period)
        
        if hist.empty:
            raise HTTPException(
                status_code=404,
                detail=f"No historical data found for {ticker}"
            )
        
        history_data = []
        for date, row in hist.iterrows():
            history_data.append({
                "date": date.strftime("%Y-%m-%d"),
                "open": row['Open'],
                "high": row['High'],
                "low": row['Low'],
                "close": row['Close'],
                "volume": int(row['Volume'])
            })
        
        return {
            "ticker": ticker.upper(),
            "period": period,
            "data": history_data
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error fetching history for {ticker}: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)