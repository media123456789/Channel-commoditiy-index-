# CCI Trading Strategy Bot - Complete Guide

## Overview

The bot now implements a complete CCI-based scalping strategy following your step-by-step rules. It automatically:
1. Identifies trends using CCI-slow (50)
2. Waits for entry signals using CCI-fast (4)
3. Places trades with proper stop-loss (using Envelopes) and take-profit
4. Manages risk (0.5-1% per trade)

## How It Works

### When You Run the Bot

```
python metatrader_bot.py
```

The bot will:

1. **Connect to MT5** using credentials from `.env` file
2. **Display configuration** (symbol, timeframe, risk settings)
3. **Start continuous monitoring loop** that:
   - Checks market conditions every 30 seconds
   - Analyzes CCI indicators
   - Places trades automatically when signals match
   - Monitors open positions

### Step-by-Step Trading Logic

#### Step A: Trend Identification (Filter)
- **CCI-slow (50)** below zero → **DOWNTREND** → Only SELL trades
- **CCI-slow (50)** above zero → **UPTREND** → Only BUY trades  
- **CCI-slow** near zero (±5) → **NO TREND** → Skip trading

#### Step B: Entry Setup (Timing)
- **In DOWNTREND**: Wait for CCI-fast to peak (above +50), then turn down
- **In UPTREND**: Wait for CCI-fast to dip (below -50), then turn up
- Confirms with **candle direction** (bullish for BUY, bearish for SELL)

#### Step C: Entry Confirmation
- Checks last candle confirms trade direction
- Bullish candle (close > open) for BUY
- Bearish candle (close < open) for SELL

#### Step D: Stop-Loss Placement
- Uses **Envelopes (period 16)** + recent swing high/low
- **SELL**: Stop above envelope upper OR swing high
- **BUY**: Stop below envelope lower OR swing low
- Keeps stops tight for scalping

#### Step E: Take-Profit
- Calculated using **Risk:Reward ratio** (default 1:1.5)
- Example: If stop is 10 pips, take-profit is 15 pips

#### Step F: Risk Management
- Risks **0.5-1%** of account balance per trade (configurable)
- Calculates position size automatically based on:
  - Account balance
  - Risk percentage
  - Distance to stop-loss
- Respects maximum positions limit

## Configuration (.env file)

```env
# MT5 Connection
MT5_LOGIN=your_account_number
MT5_PASSWORD=your_password
MT5_SERVER=your_server_name
MT5_PATH=

# Trading Settings
TRADING_SYMBOL=EURUSD          # Symbol to trade
TIMEFRAME=5                     # Minutes (5 = M5, 15 = M15, etc.)
RISK_PERCENT=0.5                # Risk per trade (0.5 = 0.5%)
RISK_REWARD_RATIO=1.5           # Risk:Reward (1.5 = 1:1.5)
MAX_POSITIONS=1                 # Max simultaneous positions
```

## Bot Behavior

### Continuous Loop
- Runs continuously checking market every 30 seconds
- Won't open new position if one already exists for the symbol
- Monitors and displays open positions

### Console Output Example

```
============================================================
CCI TRADING BOT STARTED
============================================================
Account: 12345678
Balance: 10000.00 USD
Equity: 10000.00
Free Margin: 10000.00

Trading Symbol: EURUSD
Timeframe: M5
Risk per Trade: 0.5%
Risk:Reward Ratio: 1:1.5
Max Positions: 1
CCI-slow Period: 50 (trend filter)
CCI-fast Period: 4 (entry timing)
Envelope Period: 16 (stop-loss)
============================================================

Bot is running... Press Ctrl+C to stop

=== Analyzing EURUSD ===
CCI-slow: 25.45 | Trend: UPTREND
CCI-fast: -65.23 | Entry Signal: BUY

=== Trade Setup ===
Signal: BUY
Entry Price: 1.08545
Stop Loss: 1.08450
Take Profit: 1.08683
Volume: 0.01 lots
Risk: 0.5% of account
✅ Trade placed successfully!
```

## Key Methods

### Core Strategy Methods
- `check_trend(cci_slow)` - Identifies trend direction (Step A)
- `check_entry_signal(trend, cci_fast)` - Detects entry signals (Step B)
- `check_candle_confirmation(candles, order_type)` - Confirms with candle (Step C)
- `calculate_stop_loss(...)` - Calculates stop using Envelopes (Step D)
- `calculate_take_profit(...)` - Calculates TP using R:R (Step E)
- `calculate_position_size(...)` - Calculates lot size for risk (Step F)

### Analysis Method
- `analyze_and_trade(symbol)` - Main trading analysis function that implements all steps

## Important Notes

⚠️ **Risk Warning**
- This bot trades real money
- **Test on demo account first!**
- Start with minimum risk (0.5%)
- Monitor performance closely

📊 **Best Practices**
- Don't trade during high-volatility news events
- Works best in trending markets (not sideways)
- Monitor bot regularly
- Adjust risk/reward ratio based on market conditions

🔧 **Customization**
You can modify:
- Risk percentage per trade
- Risk:Reward ratio
- Symbol and timeframe
- CCI periods (in code if needed)
- Envelope period (in code if needed)

## Stopping the Bot

Press `Ctrl+C` to stop gracefully. The bot will:
- Display final account status
- Show all open positions
- Disconnect from MT5 cleanly

## Troubleshooting

**Bot not connecting?**
- Check `.env` file credentials
- Ensure MT5 terminal is installed
- Verify server name is correct

**No trades being placed?**
- Check console output for trend/signal status
- Verify symbol is valid
- Check if market is in "NO TREND" state
- Ensure sufficient account balance

**Trades failing?**
- Check account balance and free margin
- Verify symbol is enabled for trading
- Check broker allows automated trading
- Review MT5 error codes in console

