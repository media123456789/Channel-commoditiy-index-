# MetaTrader 5 Trading Bot

A Python-based trading bot for MetaTrader 5 that uses environment variables for secure credential management.

## Features

- Secure credential storage using environment variables
- Connect to MetaTrader 5 terminal
- View account information
- Monitor open positions and pending orders
- Place buy/sell orders
- Get symbol information
- Customizable trading strategy

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Make sure MetaTrader 5 is installed on your system.

3. Copy the environment template file:
```bash
# Windows PowerShell
Copy-Item .env.example .env

# Linux/Mac
cp .env.example .env
```

4. Edit the `.env` file and add your MetaTrader 5 credentials:
```env
MT5_LOGIN=your_account_number
MT5_PASSWORD=your_password
MT5_SERVER=your_server_name
MT5_PATH=  # Optional: path to MT5 terminal
```

## Usage

### Running the Trading Bot

Run the bot:
```bash
python main.py
```

### Downloading Historical Data

Download historical data for analysis:
```bash
python data.py
```

The data downloader will:
- Connect to MT5 using credentials from `.env` file
- Download historical candle data for configured symbols
- Save CSV files in the `data/` directory
- Filenames: `SYMBOL_TIMEFRAME_YYYYMMDD.csv` (e.g., `EURUSD_M5_20241201.csv`)

**Configure symbols and timeframe** in `data.py` (CONFIG section) or `.env` file:
- Edit symbols list: `'SYMBOLS': ['EURUSD', 'GBPUSD', 'USDJPY']`
- Change timeframe: `'TIMEFRAME': 5` (5 = M5, 15 = M15, 60 = H1, etc.)
- Set candle count: `'CANDLE_COUNT': 1000`

## Configuration

The bot reads configuration from the `.env` file:

- `MT5_LOGIN`: Your MT5 account login number (integer)
- `MT5_PASSWORD`: Your MT5 account password
- `MT5_SERVER`: Your broker's server name (e.g., "YourBroker-Demo")
- `MT5_PATH`: (Optional) Path to MT5 terminal executable if not in default location

## Customization

Edit the `run()` method in the `MetaTraderBot` class to implement your trading strategy. The bot provides methods for:

- `connect()`: Connect to MT5
- `disconnect()`: Disconnect from MT5
- `get_account_info()`: Get account details
- `get_positions()`: Get all open positions
- `get_orders()`: Get all pending orders
- `get_symbol_info(symbol)`: Get symbol information
- `place_order(...)`: Place a trading order

## Example Usage

```python
from metatrader_bot import MetaTraderBot

# Create bot instance
bot = MetaTraderBot()

# Connect
if bot.connect():
    # Get account info
    info = bot.get_account_info()
    print(f"Balance: {info['balance']}")
    
    # Place a buy order
    bot.place_order("EURUSD", "BUY", 0.01, sl=1.0500, tp=1.0600)
    
    # Disconnect
    bot.disconnect()
```

## Security

- Never commit your `.env` file to version control
- The `.gitignore` file is already configured to exclude `.env`
- Keep your credentials secure and private

## Notes

- Make sure MetaTrader 5 is installed and running (or the path is correct)
- Test on a demo account before using real money
- The bot requires an active internet connection to connect to your broker's server

