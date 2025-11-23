"""
MetaTrader 5 Trading Bot with CCI Strategy
This bot implements a CCI-based scalping strategy using credentials stored in environment variables.

HOW TO CHANGE SETTINGS:
========================
You can change parameters in two ways:
1. Edit the .env file (recommended - keeps credentials secure)
2. Edit the CONFIG section below (easier for quick changes)

To change timeframe, risk, symbol, etc., modify the .env file or the values below.
"""

import os
import MetaTrader5 as mt5
from dotenv import load_dotenv
from datetime import datetime, timedelta
import time
import numpy as np

# Load environment variables from .env file
load_dotenv()

# ============================================================================
# CONFIGURATION SECTION - EASY TO EDIT PARAMETERS
# ============================================================================
# You can change these values directly or use .env file
# Values in .env file will override these defaults

# Trading Settings (can be changed in .env file)
CONFIG = {
    # Trading Symbol (e.g., 'EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD')
    'TRADING_SYMBOL': 'EURUSD',
    
    # Timeframe in minutes
    # Options: 1 (M1), 5 (M5), 15 (M15), 30 (M30), 60 (H1), 240 (H4), 1440 (D1)
    'TIMEFRAME': 5,  # Change this to your preferred timeframe (e.g., 15 for M15, 60 for H1)
    
    # Risk Management
    'RISK_PERCENT': 0.5,        # Risk per trade as % of account (0.5 = 0.5%, 1.0 = 1%)
    'RISK_REWARD_RATIO': 1.5,   # Risk:Reward ratio (1.5 = 1:1.5, 2.0 = 1:2)
        'MAX_POSITIONS': 1,         # Maximum simultaneous positions (set to 1 for one trade at a time)
    
    # CCI Strategy Parameters
    'CCI_SLOW_PERIOD': 50,      # CCI-slow period for trend detection (default: 50)
    'CCI_FAST_PERIOD': 4,       # CCI-fast period for entry timing (default: 4)
    'ENVELOPE_PERIOD': 16,      # Envelope period for stop-loss (default: 16)
    'ENVELOPE_DEVIATION': 0.1,  # Envelope deviation (10% = 0.1)
    
    # Trading Loop Settings
    'CHECK_INTERVAL': 10,       # How often to check market (seconds) - checks every 10 seconds
    'TREND_THRESHOLD': 5.0,     # CCI-slow threshold for trend detection (±5 = no trend zone)
    
    # Entry Signal Thresholds
    'CCI_FAST_ENTRY_LOW': -50,  # CCI-fast lower entry zone for BUY signals
    'CCI_FAST_ENTRY_HIGH': 50,  # CCI-fast upper entry zone for SELL signals
}

# ============================================================================


class MetaTraderBot:
    """MetaTrader 5 Trading Bot Class"""
    
    def __init__(self):
        """Initialize the bot with credentials from environment variables"""
        # MT5 Connection credentials from .env file
        self.login = int(os.getenv('MT5_LOGIN', '0'))
        self.password = os.getenv('MT5_PASSWORD', '')
        self.server = os.getenv('MT5_SERVER', '')
        self.path = os.getenv('MT5_PATH', '')  # Optional: path to MT5 terminal
        
        # Trading configuration - .env file overrides CONFIG dict above
        self.symbol = os.getenv('TRADING_SYMBOL', CONFIG['TRADING_SYMBOL'])
        self.timeframe = int(os.getenv('TIMEFRAME', str(CONFIG['TIMEFRAME'])))
        self.risk_percent = float(os.getenv('RISK_PERCENT', str(CONFIG['RISK_PERCENT'])))
        self.risk_reward_ratio = float(os.getenv('RISK_REWARD_RATIO', str(CONFIG['RISK_REWARD_RATIO'])))
        self.max_positions = int(os.getenv('MAX_POSITIONS', str(CONFIG['MAX_POSITIONS'])))
        
        # CCI Strategy parameters - can be changed in .env or CONFIG
        self.cci_slow_period = int(os.getenv('CCI_SLOW_PERIOD', str(CONFIG['CCI_SLOW_PERIOD'])))
        self.cci_fast_period = int(os.getenv('CCI_FAST_PERIOD', str(CONFIG['CCI_FAST_PERIOD'])))
        self.envelope_period = int(os.getenv('ENVELOPE_PERIOD', str(CONFIG['ENVELOPE_PERIOD'])))
        self.envelope_deviation = float(os.getenv('ENVELOPE_DEVIATION', str(CONFIG['ENVELOPE_DEVIATION'])))
        
        # Trading loop settings
        self.check_interval = int(os.getenv('CHECK_INTERVAL', str(CONFIG['CHECK_INTERVAL'])))
        self.trend_threshold = float(os.getenv('TREND_THRESHOLD', str(CONFIG['TREND_THRESHOLD'])))
        
        # Entry signal thresholds
        self.cci_fast_entry_low = float(os.getenv('CCI_FAST_ENTRY_LOW', str(CONFIG['CCI_FAST_ENTRY_LOW'])))
        self.cci_fast_entry_high = float(os.getenv('CCI_FAST_ENTRY_HIGH', str(CONFIG['CCI_FAST_ENTRY_HIGH'])))
        
        # State tracking
        self.connected = False
        self.last_cci_fast = None
        self.last_cci_slow = None
        
    def connect(self):
        """Connect to MetaTrader 5 terminal"""
        try:
            # Initialize MT5 connection
            if self.path:
                if not mt5.initialize(path=self.path):
                    print(f"initialize() failed, error code = {mt5.last_error()}")
                    return False
            else:
                if not mt5.initialize():
                    print(f"initialize() failed, error code = {mt5.last_error()}")
                    return False
            
            # Login to the trading account
            if not mt5.login(self.login, password=self.password, server=self.server):
                print(f"login() failed, error code = {mt5.last_error()}")
                mt5.shutdown()
                return False
            
            # Get account info
            account_info = mt5.account_info()
            if account_info is None:
                print("Failed to get account info")
                mt5.shutdown()
                return False
            
            self.connected = True
            
            # Display connection success
            print(f"Connected to MetaTrader 5")
            print(f"Account: {account_info.login}")
            print(f"Server: {account_info.server}")
            print(f"Balance: {account_info.balance}")
            print(f"Equity: {account_info.equity}")
            
            return True
            
        except Exception as e:
            print(f"Error connecting to MT5: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from MetaTrader 5 terminal"""
        if self.connected:
            mt5.shutdown()
            self.connected = False
            print("Disconnected from MetaTrader 5")
    
    def get_account_info(self):
        """Get current account information"""
        if not self.connected:
            print("Not connected to MT5")
            return None
        
        account_info = mt5.account_info()
        if account_info is None:
            print("Failed to get account info")
            return None
        
        return {
            'login': account_info.login,
            'balance': account_info.balance,
            'equity': account_info.equity,
            'margin': account_info.margin,
            'free_margin': account_info.margin_free,
            'margin_level': account_info.margin_level,
            'profit': account_info.profit,
            'server': account_info.server,
            'currency': account_info.currency
        }
    
    def get_positions(self):
        """Get all open positions"""
        if not self.connected:
            print("Not connected to MT5")
            return []
        
        positions = mt5.positions_get()
        if positions is None:
            print("No positions found or error occurred")
            return []
        
        return positions
    
    def get_orders(self):
        """Get all pending orders"""
        if not self.connected:
            print("Not connected to MT5")
            return []
        
        orders = mt5.orders_get()
        if orders is None:
            print("No orders found or error occurred")
            return []
        
        return orders
    
    def get_symbol_info(self, symbol):
        """Get information about a trading symbol"""
        if not self.connected:
            print("Not connected to MT5")
            return None
        
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            print(f"Symbol {symbol} not found")
            return None
        
        return symbol_info
    
    def get_candles(self, symbol, timeframe, count=200):
        """
        Get historical candle data
        
        Parameters:
        - symbol: Trading symbol (e.g., "EURUSD")
        - timeframe: Timeframe in minutes (5 = M5, 15 = M15, etc.)
        - count: Number of candles to retrieve
        
        Returns:
        - Array of candles (high, low, close, open, time, tick_volume)
        """
        if not self.connected:
            return None
        
        # Convert timeframe to MT5 constant
        tf_map = {
            1: mt5.TIMEFRAME_M1,
            5: mt5.TIMEFRAME_M5,
            15: mt5.TIMEFRAME_M15,
            30: mt5.TIMEFRAME_M30,
            60: mt5.TIMEFRAME_H1,
            240: mt5.TIMEFRAME_H4,
            1440: mt5.TIMEFRAME_D1
        }
        
        mt5_tf = tf_map.get(timeframe, mt5.TIMEFRAME_M5)
        
        # Get candles
        rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
        if rates is None or len(rates) == 0:
            print(f"Failed to get candles for {symbol}")
            return None
        
        return rates
    
    def calculate_cci(self, high, low, close, period):
        """
        Calculate Commodity Channel Index (CCI)
        
        Parameters:
        - high: Array of high prices
        - low: Array of low prices
        - close: Array of close prices
        - period: Period for CCI calculation
        
        Returns:
        - Array of CCI values
        """
        if len(close) < period:
            return None
        
        # Calculate Typical Price (TP)
        tp = (high + low + close) / 3.0
        
        # Calculate SMA of TP over period
        cci_values = np.zeros(len(close))
        
        for i in range(period - 1, len(close)):
            # Get TP values for the period
            tp_window = tp[i - period + 1:i + 1]
            sma_tp = np.mean(tp_window)
            
            # Calculate Mean Deviation
            mean_dev = np.mean(np.abs(tp_window - sma_tp))
            
            # Calculate CCI
            if mean_dev != 0:
                cci_values[i] = (tp[i] - sma_tp) / (0.015 * mean_dev)
            else:
                cci_values[i] = 0
        
        return cci_values
    
    def calculate_envelopes(self, close, period, deviation=None):
        """
        Calculate Envelopes (Moving Average with upper and lower bands)
        
        Parameters:
        - close: Array of close prices
        - period: Period for moving average
        - deviation: Deviation percentage (default from config)
        
        Returns:
        - Dictionary with 'middle', 'upper', 'lower' arrays
        """
        if deviation is None:
            deviation = self.envelope_deviation
        
        if len(close) < period:
            return None
        
        # Calculate Simple Moving Average
        sma = np.zeros(len(close))
        for i in range(period - 1, len(close)):
            sma[i] = np.mean(close[i - period + 1:i + 1])
        
        # Calculate upper and lower bands
        upper = sma * (1 + deviation)
        lower = sma * (1 - deviation)
        
        return {
            'middle': sma,
            'upper': upper,
            'lower': lower
        }
    
    def place_order(self, symbol, order_type, volume, price=None, sl=None, tp=None, comment=""):
        """
        Place an order
        
        Parameters:
        - symbol: Trading symbol (e.g., "EURUSD")
        - order_type: "BUY" or "SELL"
        - volume: Lot size (e.g., 0.01)
        - price: Price for pending orders (None for market orders)
        - sl: Stop loss price
        - tp: Take profit price
        - comment: Order comment
        """
        if not self.connected:
            print("Not connected to MT5")
            return None
        
        # Get symbol info
        symbol_info = self.get_symbol_info(symbol)
        if symbol_info is None:
            return None
        
        # Prepare trade request
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_BUY if order_type.upper() == "BUY" else mt5.ORDER_TYPE_SELL,
            "deviation": 20,
            "magic": 234000,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        # Add stop loss and take profit if provided
        if sl is not None:
            request["sl"] = sl
        if tp is not None:
            request["tp"] = tp
        
        # Get current price for market orders
        if price is None:
            tick = mt5.symbol_info_tick(symbol)
            if order_type.upper() == "BUY":
                request["price"] = tick.ask
            else:
                request["price"] = tick.bid
        
        # Send order
        result = mt5.order_send(request)
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"Order failed: {result.retcode}, {result.comment}")
            return None
        
        print(f"Order placed successfully: {result.order}")
        return result
    
    def check_trend(self, cci_slow_value):
        """
        Check trend direction using CCI-slow (Step A)
        
        Returns:
        - 'UPTREND' if CCI-slow > 0 (only BUY trades)
        - 'DOWNTREND' if CCI-slow < 0 (only SELL trades)
        - 'NO_TREND' if CCI-slow is near zero or flat
        """
        # Use configurable threshold
        if cci_slow_value > self.trend_threshold:
            return 'UPTREND'
        elif cci_slow_value < -self.trend_threshold:
            return 'DOWNTREND'
        else:
            return 'NO_TREND'
    
    def check_entry_signal(self, trend, cci_fast_values):
        """
        Check for entry signal using CCI-fast (Step B)
        
        Parameters:
        - trend: 'UPTREND' or 'DOWNTREND'
        - cci_fast_values: Array of recent CCI-fast values (need at least 3)
        
        Returns:
        - 'BUY' signal in uptrend when CCI-fast dips then turns up
        - 'SELL' signal in downtrend when CCI-fast peaks then turns down
        - None if no signal
        """
        if len(cci_fast_values) < 3:
            return None
        
        # Get the last 3 CCI-fast values
        cci_prev2 = cci_fast_values[-3]
        cci_prev = cci_fast_values[-2]
        cci_current = cci_fast_values[-1]
        
        if trend == 'UPTREND':
            # Look for dip down then turn up
            # CCI-fast was low, then starts rising
            if cci_prev < cci_prev2 and cci_current > cci_prev:
                # Confirming upward turn after dip
                if cci_prev < self.cci_fast_entry_low:  # Was in lower area
                    return 'BUY'
        
        elif trend == 'DOWNTREND':
            # Look for peak up then turn down
            # CCI-fast was high, then starts falling
            if cci_prev > cci_prev2 and cci_current < cci_prev:
                # Confirming downward turn after peak
                if cci_prev > self.cci_fast_entry_high:  # Was in upper area
                    return 'SELL'
        
        return None
    
    def calculate_stop_loss(self, symbol, order_type, envelopes, current_price, candles):
        """
        Calculate stop-loss using Envelopes (Step D)
        
        Parameters:
        - symbol: Trading symbol
        - order_type: 'BUY' or 'SELL'
        - envelopes: Dictionary with 'upper', 'lower', 'middle'
        - current_price: Current market price
        - candles: Recent candles for swing high/low
        
        Returns:
        - Stop loss price
        """
        if envelopes is None:
            return None
        
        symbol_info = self.get_symbol_info(symbol)
        if symbol_info is None:
            return None
        
        point = symbol_info.point
        
        if order_type == 'SELL':
            # Stop loss above envelope upper or swing high
            envelope_upper = envelopes['upper'][-1]
            
            # Also check recent swing high (last 5 candles)
            if len(candles) >= 5:
                recent_highs = candles[-5:]['high']
                swing_high = np.max(recent_highs)
                stop_loss = max(envelope_upper, swing_high) + (10 * point)
            else:
                stop_loss = envelope_upper + (10 * point)
            
            return stop_loss
        
        else:  # BUY
            # Stop loss below envelope lower or swing low
            envelope_lower = envelopes['lower'][-1]
            
            # Also check recent swing low (last 5 candles)
            if len(candles) >= 5:
                recent_lows = candles[-5:]['low']
                swing_low = np.min(recent_lows)
                stop_loss = min(envelope_lower, swing_low) - (10 * point)
            else:
                stop_loss = envelope_lower - (10 * point)
            
            return stop_loss
    
    def calculate_take_profit(self, entry_price, stop_loss, order_type, risk_reward_ratio):
        """
        Calculate take-profit based on risk:reward ratio (Step E)
        
        Parameters:
        - entry_price: Entry price
        - stop_loss: Stop loss price
        - order_type: 'BUY' or 'SELL'
        - risk_reward_ratio: Risk:Reward ratio (e.g., 1.5)
        
        Returns:
        - Take profit price
        """
        # Calculate risk (distance to stop loss)
        if order_type == 'BUY':
            risk = entry_price - stop_loss
            take_profit = entry_price + (risk * risk_reward_ratio)
        else:  # SELL
            risk = stop_loss - entry_price
            take_profit = entry_price - (risk * risk_reward_ratio)
        
        return take_profit
    
    def calculate_position_size(self, symbol, entry_price, stop_loss, order_type):
        """
        Calculate position size based on risk percentage (Step F)
        
        Parameters:
        - symbol: Trading symbol
        - entry_price: Entry price
        - stop_loss: Stop loss price
        - order_type: 'BUY' or 'SELL'
        
        Returns:
        - Volume (lot size)
        """
        account_info = self.get_account_info()
        if account_info is None:
            return 0.01  # Default minimum lot
        
        balance = account_info['balance']
        risk_amount = balance * (self.risk_percent / 100.0)
        
        # Calculate risk per lot
        symbol_info = self.get_symbol_info(symbol)
        if symbol_info is None:
            return 0.01
        
        tick_value = symbol_info.trade_tick_value
        tick_size = symbol_info.trade_tick_size
        
        # Calculate price difference in points
        if order_type == 'BUY':
            price_diff = entry_price - stop_loss
        else:
            price_diff = stop_loss - entry_price
        
        # Calculate risk per lot
        if tick_size > 0:
            risk_per_lot = (price_diff / tick_size) * tick_value
        else:
            # Fallback calculation
            lot_size = symbol_info.volume_min
            risk_per_lot = price_diff * lot_size * 100000  # Approximation
        
        if risk_per_lot <= 0:
            return 0.01
        
        # Calculate required lot size
        lot_size = risk_amount / risk_per_lot
        
        # Round to minimum lot size and ensure within limits
        min_lot = symbol_info.volume_min
        max_lot = symbol_info.volume_max
        lot_step = symbol_info.volume_step
        
        if lot_size < min_lot:
            lot_size = min_lot
        elif lot_size > max_lot:
            lot_size = max_lot
        else:
            # Round to lot step
            lot_size = round(lot_size / lot_step) * lot_step
        
        return lot_size
    
    def has_open_position(self, symbol):
        """Check if there's already an open position for this symbol"""
        positions = self.get_positions()
        for position in positions:
            if position.symbol == symbol:
                return True
        return False
    
    def check_candle_confirmation(self, candles, order_type):
        """
        Check for candle confirmation (Step C)
        
        Parameters:
        - candles: Recent candles
        - order_type: 'BUY' or 'SELL'
        
        Returns:
        - True if candle confirms direction, False otherwise
        """
        if len(candles) < 2:
            return False
        
        # Get the last candle
        last_candle = candles[-1]
        open_price = last_candle['open']
        close_price = last_candle['close']
        
        # Simple confirmation: check if last candle is in the direction we want to trade
        if order_type == 'BUY':
            # Bullish candle (close > open) confirms buy
            return close_price > open_price
        else:  # SELL
            # Bearish candle (close < open) confirms sell
            return close_price < open_price
    
    def analyze_and_trade(self, symbol):
        """
        Main trading analysis function - implements CCI strategy (Steps A-F)
        
        Returns:
        - True if trade was placed, False otherwise
        """
        print(f"\n=== Analyzing {symbol} ===")
        
        # Get candles (need enough for CCI-slow period 50 + some buffer)
        candles = self.get_candles(symbol, self.timeframe, count=100)
        if candles is None or len(candles) < 60:
            print(f"Not enough candle data for {symbol}")
            return False
        
        # Extract price arrays
        high = candles['high']
        low = candles['low']
        close = candles['close']
        
        # Calculate CCI indicators
        cci_slow = self.calculate_cci(high, low, close, self.cci_slow_period)
        cci_fast = self.calculate_cci(high, low, close, self.cci_fast_period)
        
        if cci_slow is None or cci_fast is None:
            print("Failed to calculate CCI indicators")
            return False
        
        # Get latest values
        current_cci_slow = cci_slow[-1]
        current_cci_fast = cci_fast[-1]
        
        # Step A: Identify trend using CCI-slow
        trend = self.check_trend(current_cci_slow)
        print(f"CCI-slow: {current_cci_slow:.2f} | Trend: {trend}")
        
        if trend == 'NO_TREND':
            print("No clear trend - skipping trade")
            return False
        
        # Check if we already have a position
        if self.has_open_position(symbol):
            print(f"Already have an open position for {symbol} - skipping")
            return False
        
        # Step B: Check for entry signal using CCI-fast
        entry_signal = self.check_entry_signal(trend, cci_fast)
        print(f"CCI-fast: {current_cci_fast:.2f} | Entry Signal: {entry_signal}")
        
        if entry_signal is None:
            print("No entry signal detected")
            return False
        
        # Step C: Confirm with candle
        if not self.check_candle_confirmation(candles, entry_signal):
            print("Candle confirmation failed")
            return False
        
        # Get current price
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            print("Failed to get current price")
            return False
        
        entry_price = tick.ask if entry_signal == 'BUY' else tick.bid
        
        # Calculate Envelopes for stop-loss
        envelopes = self.calculate_envelopes(close, self.envelope_period)
        
        # Step D: Calculate stop-loss
        stop_loss = self.calculate_stop_loss(symbol, entry_signal, envelopes, entry_price, candles)
        if stop_loss is None:
            print("Failed to calculate stop-loss")
            return False
        
        # Step E: Calculate take-profit
        take_profit = self.calculate_take_profit(entry_price, stop_loss, entry_signal, self.risk_reward_ratio)
        
        # Step F: Calculate position size based on risk
        volume = self.calculate_position_size(symbol, entry_price, stop_loss, entry_signal)
        
        print(f"\n=== Trade Setup ===")
        print(f"Signal: {entry_signal}")
        print(f"Entry Price: {entry_price:.5f}")
        print(f"Stop Loss: {stop_loss:.5f}")
        print(f"Take Profit: {take_profit:.5f}")
        print(f"Volume: {volume:.2f} lots")
        print(f"Risk: {self.risk_percent}% of account")
        
        # Check if we've reached max positions
        positions = self.get_positions()
        if len(positions) >= self.max_positions:
            print(f"Maximum positions ({self.max_positions}) reached - skipping trade")
            return False
        
        # Place the order
        comment = f"CCI-Strategy-{trend}"
        result = self.place_order(
            symbol=symbol,
            order_type=entry_signal,
            volume=volume,
            sl=stop_loss,
            tp=take_profit,
            comment=comment
        )
        
        if result:
            print(f"✅ Trade placed successfully!")
            return True
        else:
            print(f"❌ Failed to place trade")
            return False
    
    def run(self):
        """Main bot loop - CCI Strategy continuous monitoring"""
        if not self.connect():
            print("Failed to connect to MT5")
            return
        
        try:
            # Display initial account info
            print("\n" + "="*60)
            print("CCI TRADING BOT STARTED")
            print("="*60)
            account_info = self.get_account_info()
            if account_info:
                print(f"Account: {account_info['login']}")
                print(f"Balance: {account_info['balance']:.2f} {account_info['currency']}")
                print(f"Equity: {account_info['equity']:.2f}")
                print(f"Free Margin: {account_info['free_margin']:.2f}")
            
            print(f"\nTrading Symbol: {self.symbol}")
            print(f"Timeframe: M{self.timeframe}")
            print(f"Risk per Trade: {self.risk_percent}%")
            print(f"Risk:Reward Ratio: 1:{self.risk_reward_ratio}")
            print(f"Max Positions: {self.max_positions}")
            print(f"CCI-slow Period: {self.cci_slow_period} (trend filter)")
            print(f"CCI-fast Period: {self.cci_fast_period} (entry timing)")
            print(f"Envelope Period: {self.envelope_period} (stop-loss)")
            print("="*60)
            print("\nBot is running... Press Ctrl+C to stop\n")
            
            # Main trading loop
            loop_count = 0
            while True:
                loop_count += 1
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                
                try:
                    # Get current positions - ensure only one trade at a time
                    positions = self.get_positions()
                    open_symbols = [pos.symbol for pos in positions]
                    
                    # Display status every 10 loops (to avoid spam)
                    if loop_count % 10 == 0:
                        print(f"\n[{current_time}] Loop #{loop_count} - Checking market conditions...")
                    
                    # Monitor positions (could add trailing stop logic here)
                    if positions:
                        if loop_count % 10 == 0:
                            print(f"Open Positions: {len(positions)} (Max: {self.max_positions})")
                            for pos in positions:
                                profit = pos.profit
                                print(f"  {pos.symbol}: {pos.volume} lots | Profit: {profit:.2f}")
                    
                    # Only trade if we have no open positions (one trade at a time)
                    if len(positions) == 0:
                        # No positions - check for new trade opportunity
                        self.analyze_and_trade(self.symbol)
                    else:
                        # Already have position(s) - skip trading, just monitor
                        if loop_count % 10 == 0:
                            print(f"Already have {len(positions)} position(s) - waiting for close before new trade...")
                    
                    # Wait before next loop (configurable check interval)
                    time.sleep(self.check_interval)
                    
                except Exception as e:
                    print(f"Error in trading loop: {e}")
                    time.sleep(self.check_interval)  # Wait before retrying
            
        except KeyboardInterrupt:
            print("\n\n" + "="*60)
            print("Bot stopped by user (Ctrl+C)")
            print("="*60)
            
            # Display final account status
            account_info = self.get_account_info()
            if account_info:
                print(f"\nFinal Account Status:")
                print(f"Balance: {account_info['balance']:.2f}")
                print(f"Equity: {account_info['equity']:.2f}")
                print(f"Profit: {account_info['profit']:.2f}")
            
            positions = self.get_positions()
            if positions:
                print(f"\nOpen Positions: {len(positions)}")
                for pos in positions:
                    print(f"  {pos.symbol}: {pos.volume} lots | Profit: {pos.profit:.2f}")
            
        except Exception as e:
            print(f"\nFatal error in bot: {e}")
        finally:
            self.disconnect()


def main():
    """Main function to run the bot"""
    bot = MetaTraderBot()
    bot.run()


if __name__ == "__main__":
    main()

