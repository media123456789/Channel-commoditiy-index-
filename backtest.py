"""
MetaTrader 5 CCI Strategy Backtester
Backtests the CCI strategy from main.py using historical CSV data from data.py

How to use:
1. First download data: python data.py
2. Then run backtest: python backtest.py
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime
import glob
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle

# ============================================================================
# CONFIGURATION SECTION - EASY TO EDIT PARAMETERS
# ============================================================================

CONFIG = {
    # CSV file to backtest (from data directory)
    'CSV_FILE': 'data\XAUUSD_H1_20251122.csv',  # Specify CSV file path, or set to None to auto-detect
    'DATA_DIR': 'data',  # Directory where CSV files are stored
    
    # Chart output settings
    'SAVE_CHARTS': True,  # Save charts to files
    'CHARTS_DIR': 'cci',  # Directory to save charts
    
    # Trading Symbol (used for display, auto-detected from CSV filename)
    'SYMBOL': 'XAUUSD',
    
    # Initial account balance for backtesting
    'INITIAL_BALANCE': 10000.0,  # Starting balance in account currency
    
    # Risk Management (same as main.py)
    'RISK_PERCENT': 0.5,        # Risk per trade as % of account (0.5 = 0.5%)
    'RISK_REWARD_RATIO': 1.5,   # Risk:Reward ratio (1.5 = 1:1.5, 2.0 = 1:2)
    'MAX_POSITIONS': 10,         # Maximum simultaneous positions (set to 1 for one trade at a time)
    
    # CCI Strategy Parameters (same as main.py)
    'CCI_SLOW_PERIOD': 50,      # CCI-slow period for trend detection
    'CCI_FAST_PERIOD': 4,       # CCI-fast period for entry timing
    'ENVELOPE_PERIOD': 16,      # Envelope period for stop-loss
    'ENVELOPE_DEVIATION': 0.1,  # Envelope deviation (10% = 0.1)
    
    # Strategy Settingspyth
    'TREND_THRESHOLD': 5.0,     # CCI-slow threshold for trend detection (±5 = no trend zone)
    'CCI_FAST_ENTRY_LOW': -50,  # CCI-fast lower entry zone for BUY signals
    'CCI_FAST_ENTRY_HIGH': 50,  # CCI-fast upper entry zone for SELL signals
    
    # Point value (pips per point) - adjust based on your symbol
    # For EURUSD: 0.0001 = 1 pip, so 1 point = 10000 pips
    # For XAUUSD (Gold): 0.01 = 1 pip, so 1 point = 100 pips
    'POINT_VALUE': 0.01,        # 0.0001 for EUR/USD, 0.01 for JPY pairs and Gold (XAUUSD), 0.1 for some gold
    
    # Minimum lot size
    'MIN_LOT_SIZE': 0.01,
}


class CCITrade:
    """Represents a single trade"""
    def __init__(self, entry_idx, entry_price, order_type, stop_loss, take_profit, volume, balance):
        self.entry_idx = entry_idx
        self.entry_time = None
        self.entry_price = entry_price
        self.order_type = order_type  # 'BUY' or 'SELL'
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.volume = volume
        self.exit_idx = None
        self.exit_time = None
        self.exit_price = None
        self.exit_reason = None  # 'SL', 'TP', or 'END'
        self.profit = 0.0
        self.profit_pips = 0.0
        self.entry_balance = balance


class CCIStrategyBacktester:
    """Backtests CCI Strategy from main.py"""
    
    def __init__(self):
        """Initialize backtester with configuration"""
        self.config = CONFIG
        
        # Load configuration
        self.symbol = self.config['SYMBOL']
        self.initial_balance = self.config['INITIAL_BALANCE']
        self.risk_percent = self.config['RISK_PERCENT']
        self.risk_reward_ratio = self.config['RISK_REWARD_RATIO']
        self.max_positions = self.config['MAX_POSITIONS']
        
        # Strategy parameters
        self.cci_slow_period = self.config['CCI_SLOW_PERIOD']
        self.cci_fast_period = self.config['CCI_FAST_PERIOD']
        self.envelope_period = self.config['ENVELOPE_PERIOD']
        self.envelope_deviation = self.config['ENVELOPE_DEVIATION']
        self.trend_threshold = self.config['TREND_THRESHOLD']
        self.cci_fast_entry_low = self.config['CCI_FAST_ENTRY_LOW']
        self.cci_fast_entry_high = self.config['CCI_FAST_ENTRY_HIGH']
        
        # Trading settings
        self.point_value = self.config['POINT_VALUE']
        self.min_lot_size = self.config['MIN_LOT_SIZE']
        
        # Data
        self.df = None
        self.cci_slow = None
        self.cci_fast = None
        self.envelopes = None
        
        # Results
        self.balance = self.initial_balance
        self.equity = self.initial_balance
        self.trades = []
        self.current_trade = None
        self.equity_curve = []  # Track equity over time
        
        # Chart settings
        self.save_charts = self.config.get('SAVE_CHARTS', True)
        self.charts_dir = self.config.get('CHARTS_DIR', 'cci')
        
    def load_csv_data(self, csv_file=None):
        """Load historical data from CSV file"""
        if csv_file is None:
            # Auto-detect latest CSV file
            data_dir = self.config['DATA_DIR']
            csv_pattern = os.path.join(data_dir, '*.csv')
            csv_files = glob.glob(csv_pattern)
            
            if not csv_files:
                print(f"❌ No CSV files found in {data_dir} directory")
                print(f"   Please run data.py first to download historical data")
                return False
            
            # Get latest file
            csv_file = max(csv_files, key=os.path.getmtime)
            print(f"📁 Auto-selected CSV file: {os.path.basename(csv_file)}")
        
        try:
            # Load CSV
            self.df = pd.read_csv(csv_file)
            
            # Ensure Time column is datetime
            if 'Time' in self.df.columns:
                self.df['Time'] = pd.to_datetime(self.df['Time'])
            
            # Extract symbol from filename if possible
            filename = os.path.basename(csv_file)
            if '_' in filename:
                symbol_from_file = filename.split('_')[0]
                self.symbol = symbol_from_file
            
            print(f"✅ Loaded {len(self.df)} candles for {self.symbol}")
            print(f"   Date range: {self.df['Time'].min()} to {self.df['Time'].max()}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error loading CSV file: {e}")
            return False
    
    def calculate_cci(self, high, low, close, period):
        """Calculate Commodity Channel Index (CCI) - same as main.py"""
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
        """Calculate Envelopes - same as main.py"""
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
    
    def check_trend(self, cci_slow_value):
        """Check trend direction - same as main.py"""
        if cci_slow_value > self.trend_threshold:
            return 'UPTREND'
        elif cci_slow_value < -self.trend_threshold:
            return 'DOWNTREND'
        else:
            return 'NO_TREND'
    
    def check_entry_signal(self, trend, cci_fast_values, idx):
        """Check for entry signal - same as main.py"""
        if idx < 2 or len(cci_fast_values) < idx + 1:
            return None
        
        # Get the last 3 CCI-fast values
        cci_prev2 = cci_fast_values[idx - 2]
        cci_prev = cci_fast_values[idx - 1]
        cci_current = cci_fast_values[idx]
        
        if trend == 'UPTREND':
            # Look for dip down then turn up
            if cci_prev < cci_prev2 and cci_current > cci_prev:
                if cci_prev < self.cci_fast_entry_low:
                    return 'BUY'
        
        elif trend == 'DOWNTREND':
            # Look for peak up then turn down
            if cci_prev > cci_prev2 and cci_current < cci_prev:
                if cci_prev > self.cci_fast_entry_high:
                    return 'SELL'
        
        return None
    
    def check_candle_confirmation(self, idx, order_type):
        """Check for candle confirmation - same as main.py"""
        if idx >= len(self.df):
            return False
        
        row = self.df.iloc[idx]
        open_price = row['Open']
        close_price = row['Close']
        
        if order_type == 'BUY':
            return close_price > open_price
        else:  # SELL
            return close_price < open_price
    
    def calculate_stop_loss(self, idx, order_type):
        """Calculate stop-loss - same as main.py"""
        if self.envelopes is None:
            return None
        
        row = self.df.iloc[idx]
        entry_price = row['Close']
        
        # Get point value (pips)
        point = self.point_value
        
        if order_type == 'SELL':
            envelope_upper = self.envelopes['upper'][idx]
            
            # Check recent swing high (last 5 candles)
            if idx >= 4:
                recent_highs = self.df.iloc[idx-4:idx+1]['High'].values
                swing_high = np.max(recent_highs)
                stop_loss = max(envelope_upper, swing_high) + (10 * point)
            else:
                stop_loss = envelope_upper + (10 * point)
            
            return stop_loss
        
        else:  # BUY
            envelope_lower = self.envelopes['lower'][idx]
            
            # Check recent swing low (last 5 candles)
            if idx >= 4:
                recent_lows = self.df.iloc[idx-4:idx+1]['Low'].values
                swing_low = np.min(recent_lows)
                stop_loss = min(envelope_lower, swing_low) - (10 * point)
            else:
                stop_loss = envelope_lower - (10 * point)
            
            return stop_loss
    
    def calculate_take_profit(self, entry_price, stop_loss, order_type):
        """Calculate take-profit - same as main.py"""
        if order_type == 'BUY':
            risk = entry_price - stop_loss
            take_profit = entry_price + (risk * self.risk_reward_ratio)
        else:  # SELL
            risk = stop_loss - entry_price
            take_profit = entry_price - (risk * self.risk_reward_ratio)
        
        return take_profit
    
    def calculate_position_size(self, entry_price, stop_loss, order_type):
        """Calculate position size based on risk - same as main.py"""
        # Calculate risk per lot
        if order_type == 'BUY':
            price_diff = entry_price - stop_loss
        else:
            price_diff = stop_loss - entry_price
        
        # Risk amount
        risk_amount = self.balance * (self.risk_percent / 100.0)
        
        # Calculate lot size (simplified - assuming 1 lot = 100,000 units for major pairs)
        # Risk per lot = price_diff * 100000 (for 1 lot)
        if price_diff > 0:
            risk_per_lot = price_diff * 100000  # Simplified calculation
            lot_size = risk_amount / risk_per_lot
            
            # Round to minimum lot size
            if lot_size < self.min_lot_size:
                lot_size = self.min_lot_size
            else:
                lot_size = round(lot_size / 0.01) * 0.01  # Round to 0.01
            
            return lot_size
        
        return self.min_lot_size
    
    def check_trade_exit(self, trade, idx):
        """Check if trade should be closed"""
        if idx >= len(self.df):
            return None, None
        
        row = self.df.iloc[idx]
        high = row['High']
        low = row['Low']
        
        if trade.order_type == 'BUY':
            # Check take profit
            if high >= trade.take_profit:
                return trade.take_profit, 'TP'
            # Check stop loss
            if low <= trade.stop_loss:
                return trade.stop_loss, 'SL'
        else:  # SELL
            # Check take profit
            if low <= trade.take_profit:
                return trade.take_profit, 'TP'
            # Check stop loss
            if high >= trade.stop_loss:
                return trade.stop_loss, 'SL'
        
        return None, None
    
    def close_trade(self, trade, exit_idx, exit_price, exit_reason):
        """Close a trade and calculate profit"""
        trade.exit_idx = exit_idx
        trade.exit_time = self.df.iloc[exit_idx]['Time']
        trade.exit_price = exit_price
        trade.exit_reason = exit_reason
        
        # Calculate profit in pips
        if trade.order_type == 'BUY':
            price_diff = exit_price - trade.entry_price
        else:  # SELL
            price_diff = trade.entry_price - exit_price
        
        trade.profit_pips = price_diff / self.point_value
        
        # Calculate profit in account currency
        # Simplified: 1 pip = $10 per lot for EURUSD
        pip_value = trade.volume * 10  # $10 per lot per pip for major pairs
        trade.profit = trade.profit_pips * pip_value
        
        # Update balance
        self.balance += trade.profit
        self.equity = self.balance
        
        # Track equity
        self.equity_curve.append({
            'idx': exit_idx,
            'time': trade.exit_time,
            'equity': self.equity
        })
        
        self.current_trade = None
    
    def run_backtest(self):
        """Run the backtest"""
        print("\n" + "="*60)
        print("CCI STRATEGY BACKTEST")
        print("="*60)
        
        # Load data
        if not self.load_csv_data(self.config['CSV_FILE']):
            return
        
        print(f"\nInitial Balance: ${self.initial_balance:,.2f}")
        print(f"Risk per Trade: {self.risk_percent}%")
        print(f"Risk:Reward Ratio: 1:{self.risk_reward_ratio}")
        print(f"CCI-slow Period: {self.cci_slow_period}")
        print(f"CCI-fast Period: {self.cci_fast_period}")
        print(f"Envelope Period: {self.envelope_period}")
        print("="*60)
        print("\nRunning backtest...\n")
        
        # Calculate indicators
        print("Calculating indicators...")
        high = self.df['High'].values
        low = self.df['Low'].values
        close = self.df['Close'].values
        
        self.cci_slow = self.calculate_cci(high, low, close, self.cci_slow_period)
        self.cci_fast = self.calculate_cci(high, low, close, self.cci_fast_period)
        self.envelopes = self.calculate_envelopes(close, self.envelope_period, self.envelope_deviation)
        
        print(f"✅ Indicators calculated\n")
        
        # Initialize equity curve
        self.equity_curve = [{'idx': 0, 'time': self.df.iloc[0]['Time'], 'equity': self.initial_balance}]
        
        # Debug statistics
        trend_stats = {'UPTREND': 0, 'DOWNTREND': 0, 'NO_TREND': 0}
        signal_count = 0
        candle_reject_count = 0
        trend_check_count = 0
        candle_confirmation_count = 0
        
        # Start from index where we have all indicators
        start_idx = max(self.cci_slow_period, self.envelope_period)
        
        # Main backtest loop
        for idx in range(start_idx, len(self.df)):
            # Check if we need to close current trade FIRST (before looking for new ones)
            if self.current_trade is not None:
                exit_price, exit_reason = self.check_trade_exit(self.current_trade, idx)
                if exit_price is not None:
                    self.close_trade(self.current_trade, idx, exit_price, exit_reason)
                    self.current_trade = None  # CRITICAL: Clear current trade after closing to allow new trades
            
            # Only look for new trades if we don't have one (one trade at a time)
            if self.current_trade is None:
                # Step A: Check trend
                trend = self.check_trend(self.cci_slow[idx])
                trend_stats[trend] += 1
                
                if trend != 'NO_TREND':
                    trend_check_count += 1
                    # Step B: Check entry signal
                    entry_signal = self.check_entry_signal(trend, self.cci_fast, idx)
                    
                    if entry_signal is not None:
                        signal_count += 1
                        # Step C: Candle confirmation
                        if self.check_candle_confirmation(idx, entry_signal):
                            candle_confirmation_count += 1
                            # Get entry price
                            row = self.df.iloc[idx]
                            entry_price = row['Close']  # Use close price for backtest
                            
                            # Calculate stop-loss and take-profit
                            stop_loss = self.calculate_stop_loss(idx, entry_signal)
                            
                            if stop_loss is not None:
                                take_profit = self.calculate_take_profit(entry_price, stop_loss, entry_signal)
                                
                                # Calculate position size
                                volume = self.calculate_position_size(entry_price, stop_loss, entry_signal)
                                
                                # Open trade
                                self.current_trade = CCITrade(
                                    entry_idx=idx,
                                    entry_price=entry_price,
                                    order_type=entry_signal,
                                    stop_loss=stop_loss,
                                    take_profit=take_profit,
                                    volume=volume,
                                    balance=self.balance
                                )
                                self.current_trade.entry_time = row['Time']
                                self.trades.append(self.current_trade)
                        else:
                            candle_reject_count += 1
            
            # Close trade at end of data if still open
            if idx == len(self.df) - 1 and self.current_trade is not None:
                exit_price = self.df.iloc[idx]['Close']
                self.close_trade(self.current_trade, idx, exit_price, 'END')
                self.current_trade = None
        
        # Print debug statistics
        total_candles = len(self.df) - start_idx
        print("\n" + "="*60)
        print("STRATEGY ANALYSIS")
        print("="*60)
        print(f"Total candles analyzed: {total_candles}")
        print(f"Trend distribution:")
        print(f"  UPTREND: {trend_stats['UPTREND']} ({trend_stats['UPTREND']/total_candles*100:.1f}%)")
        print(f"  DOWNTREND: {trend_stats['DOWNTREND']} ({trend_stats['DOWNTREND']/total_candles*100:.1f}%)")
        print(f"  NO_TREND: {trend_stats['NO_TREND']} ({trend_stats['NO_TREND']/total_candles*100:.1f}%)")
        print(f"\nEntry signal statistics:")
        print(f"  Trends detected: {trend_check_count}")
        print(f"  Entry signals found: {signal_count}")
        print(f"  Candle confirmations passed: {candle_confirmation_count}")
        print(f"  Candle confirmations rejected: {candle_reject_count}")
        print(f"  Total trades executed: {len(self.trades)}")
        print("="*60)
        print()
        
        # Print results
        self.print_results()
        
        # Generate and save charts
        if self.save_charts:
            self.generate_charts()
    
    def print_results(self):
        """Print backtest results"""
        print("\n" + "="*60)
        print("BACKTEST RESULTS")
        print("="*60)
        
        # Statistics
        total_trades = len(self.trades) + (1 if self.current_trade is None and len([t for t in self.trades]) > 0 else 0)
        all_trades = [t for t in self.trades if t.exit_reason is not None]
        
        if self.current_trade is not None and self.current_trade.exit_reason is not None:
            all_trades.append(self.current_trade)
        
        if not all_trades:
            print("\n❌ No trades executed during backtest period")
            print(f"Final Balance: ${self.balance:,.2f}")
            print(f"Note: Make sure you have enough historical data and strategy conditions are met")
            return
        
        winning_trades = [t for t in all_trades if t.profit > 0]
        losing_trades = [t for t in all_trades if t.profit < 0]
        
        total_profit = sum(t.profit for t in all_trades)
        winning_profit = sum(t.profit for t in winning_trades) if winning_trades else 0
        losing_profit = sum(t.profit for t in losing_trades) if losing_trades else 0
        
        win_rate = (len(winning_trades) / len(all_trades) * 100) if all_trades else 0
        
        print(f"\n📊 Trade Statistics:")
        print(f"   Total Trades: {len(all_trades)}")
        print(f"   Winning Trades: {len(winning_trades)} ({win_rate:.1f}%)")
        print(f"   Losing Trades: {len(losing_trades)}")
        
        print(f"\n💰 Profit & Loss:")
        print(f"   Initial Balance: ${self.initial_balance:,.2f}")
        print(f"   Final Balance: ${self.balance:,.2f}")
        print(f"   Total Profit: ${total_profit:,.2f}")
        print(f"   Return: {(total_profit / self.initial_balance * 100):.2f}%")
        print(f"   Winning Total: ${winning_profit:,.2f}")
        print(f"   Losing Total: ${losing_profit:,.2f}")
        
        if winning_trades:
            avg_win = winning_profit / len(winning_trades)
            print(f"   Average Win: ${avg_win:,.2f}")
        
        if losing_trades:
            avg_loss = losing_profit / len(losing_trades)
            print(f"   Average Loss: ${avg_loss:,.2f}")
        
        if losing_trades and winning_trades:
            profit_factor = abs(winning_profit / losing_profit) if losing_profit != 0 else float('inf')
            print(f"   Profit Factor: {profit_factor:.2f}")
        
        # Show recent trades
        print(f"\n📈 Recent Trades (last 10):")
        recent_trades = all_trades[-10:] if len(all_trades) > 10 else all_trades
        for trade in recent_trades:
            status = "✅ WIN" if trade.profit > 0 else "❌ LOSS"
            print(f"   {status} | {trade.order_type} | Entry: {trade.entry_price:.5f} | "
                  f"Exit: {trade.exit_price:.5f} | {trade.exit_reason} | "
                  f"Profit: ${trade.profit:,.2f} ({trade.profit_pips:.1f} pips)")
        
        print("="*60)
    
    def generate_charts(self):
        """Generate and save visualization charts"""
        if not self.trades or self.df is None or self.df.empty:
            print("\n⚠️  No trades to visualize")
            return
        
        print("\n📊 Generating charts...")
        
        # Create charts directory if it doesn't exist
        if not os.path.exists(self.charts_dir):
            os.makedirs(self.charts_dir)
            print(f"   Created directory: {self.charts_dir}")
        
        # Get completed trades
        all_trades = [t for t in self.trades if t.exit_reason is not None]
        
        if not all_trades:
            print("   ❌ No completed trades to visualize")
            return
        
        # Set style
        plt.style.use('seaborn-v0_8-darkgrid')
        
        # Generate charts
        self.plot_price_chart(all_trades)
        self.plot_cci_indicators()
        self.plot_equity_curve()
        self.plot_trade_distribution(all_trades)
        
        print(f"   ✅ Charts saved to '{self.charts_dir}/' directory")
    
    def plot_price_chart(self, trades):
        """Plot price chart with entry/exit points"""
        fig, ax = plt.subplots(figsize=(16, 8))
        
        # Plot price
        ax.plot(self.df['Time'], self.df['Close'], label='Close Price', linewidth=1, color='#1f77b4', alpha=0.7)
        
        # Plot envelopes
        if self.envelopes is not None:
            start_idx = self.envelope_period - 1
            ax.plot(self.df['Time'][start_idx:], self.envelopes['upper'][start_idx:], 
                   label='Envelope Upper', color='orange', linestyle='--', alpha=0.5, linewidth=0.8)
            ax.plot(self.df['Time'][start_idx:], self.envelopes['middle'][start_idx:], 
                   label='Envelope Middle', color='gray', linestyle='--', alpha=0.5, linewidth=0.8)
            ax.plot(self.df['Time'][start_idx:], self.envelopes['lower'][start_idx:], 
                   label='Envelope Lower', color='orange', linestyle='--', alpha=0.5, linewidth=0.8)
        
        # Plot entry points (green for BUY, red for SELL)
        buy_trades = [t for t in trades if t.order_type == 'BUY']
        sell_trades = [t for t in trades if t.order_type == 'SELL']
        
        if buy_trades:
            buy_entry_times = [t.entry_time for t in buy_trades]
            buy_entry_prices = [t.entry_price for t in buy_trades]
            ax.scatter(buy_entry_times, buy_entry_prices, color='green', marker='^', 
                      s=100, label='BUY Entry', zorder=5, edgecolors='darkgreen', linewidths=1)
            
            # Plot stop loss and take profit for BUY trades
            for trade in buy_trades:
                ax.plot([trade.entry_time, trade.exit_time], [trade.stop_loss, trade.stop_loss], 
                       color='red', linestyle=':', linewidth=1, alpha=0.5)
                ax.plot([trade.entry_time, trade.exit_time], [trade.take_profit, trade.take_profit], 
                       color='green', linestyle=':', linewidth=1, alpha=0.5)
        
        if sell_trades:
            sell_entry_times = [t.entry_time for t in sell_trades]
            sell_entry_prices = [t.entry_price for t in sell_trades]
            ax.scatter(sell_entry_times, sell_entry_prices, color='red', marker='v', 
                      s=100, label='SELL Entry', zorder=5, edgecolors='darkred', linewidths=1)
            
            # Plot stop loss and take profit for SELL trades
            for trade in sell_trades:
                ax.plot([trade.entry_time, trade.exit_time], [trade.stop_loss, trade.stop_loss], 
                       color='red', linestyle=':', linewidth=1, alpha=0.5)
                ax.plot([trade.entry_time, trade.exit_time], [trade.take_profit, trade.take_profit], 
                       color='green', linestyle=':', linewidth=1, alpha=0.5)
        
        # Plot exit points
        winning_trades = [t for t in trades if t.profit > 0]
        losing_trades = [t for t in trades if t.profit <= 0]
        
        if winning_trades:
            win_exit_times = [t.exit_time for t in winning_trades]
            win_exit_prices = [t.exit_price for t in winning_trades]
            ax.scatter(win_exit_times, win_exit_prices, color='lime', marker='x', 
                      s=150, label='Winning Exit', zorder=5, linewidths=2)
        
        if losing_trades:
            loss_exit_times = [t.exit_time for t in losing_trades]
            loss_exit_prices = [t.exit_price for t in losing_trades]
            ax.scatter(loss_exit_times, loss_exit_prices, color='red', marker='x', 
                      s=150, label='Losing Exit', zorder=5, linewidths=2)
        
        ax.set_xlabel('Time', fontsize=12)
        ax.set_ylabel('Price', fontsize=12)
        ax.set_title(f'{self.symbol} - Price Chart with Trades', fontsize=14, fontweight='bold')
        ax.legend(loc='best', fontsize=10)
        ax.grid(True, alpha=0.3)
        
        # Format x-axis dates
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        # Save chart
        chart_path = os.path.join(self.charts_dir, f'{self.symbol}_price_chart.png')
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"   ✅ Saved: {chart_path}")
    
    def plot_cci_indicators(self):
        """Plot CCI indicators"""
        if self.cci_slow is None or self.cci_fast is None:
            return
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10), sharex=True)
        
        # Plot CCI-slow
        start_idx_slow = self.cci_slow_period - 1
        ax1.plot(self.df['Time'][start_idx_slow:], self.cci_slow[start_idx_slow:], 
                label=f'CCI-Slow ({self.cci_slow_period})', color='blue', linewidth=1.5)
        ax1.axhline(y=self.trend_threshold, color='green', linestyle='--', alpha=0.5, label='Uptrend Threshold')
        ax1.axhline(y=-self.trend_threshold, color='red', linestyle='--', alpha=0.5, label='Downtrend Threshold')
        ax1.axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=0.8)
        ax1.fill_between(self.df['Time'][start_idx_slow:], self.trend_threshold, 
                        self.cci_slow[start_idx_slow:], where=(self.cci_slow[start_idx_slow:] > self.trend_threshold),
                        alpha=0.2, color='green', label='Uptrend Zone')
        ax1.fill_between(self.df['Time'][start_idx_slow:], -self.trend_threshold, 
                        self.cci_slow[start_idx_slow:], where=(self.cci_slow[start_idx_slow:] < -self.trend_threshold),
                        alpha=0.2, color='red', label='Downtrend Zone')
        ax1.set_ylabel('CCI-Slow', fontsize=12)
        ax1.set_title(f'{self.symbol} - CCI Indicators', fontsize=14, fontweight='bold')
        ax1.legend(loc='best', fontsize=9)
        ax1.grid(True, alpha=0.3)
        
        # Plot CCI-fast
        start_idx_fast = self.cci_fast_period - 1
        ax2.plot(self.df['Time'][start_idx_fast:], self.cci_fast[start_idx_fast:], 
                label=f'CCI-Fast ({self.cci_fast_period})', color='purple', linewidth=1.5)
        ax2.axhline(y=self.cci_fast_entry_high, color='orange', linestyle='--', alpha=0.5, 
                   label=f'Entry High ({self.cci_fast_entry_high})')
        ax2.axhline(y=self.cci_fast_entry_low, color='cyan', linestyle='--', alpha=0.5, 
                   label=f'Entry Low ({self.cci_fast_entry_low})')
        ax2.axhline(y=0, color='black', linestyle='-', alpha=0.3, linewidth=0.8)
        ax2.fill_between(self.df['Time'][start_idx_fast:], self.cci_fast_entry_high, 300,
                        alpha=0.1, color='orange', label='SELL Entry Zone')
        ax2.fill_between(self.df['Time'][start_idx_fast:], -300, self.cci_fast_entry_low,
                        alpha=0.1, color='cyan', label='BUY Entry Zone')
        ax2.set_xlabel('Time', fontsize=12)
        ax2.set_ylabel('CCI-Fast', fontsize=12)
        ax2.legend(loc='best', fontsize=9)
        ax2.grid(True, alpha=0.3)
        
        # Format x-axis dates
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        # Save chart
        chart_path = os.path.join(self.charts_dir, f'{self.symbol}_cci_indicators.png')
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"   ✅ Saved: {chart_path}")
    
    def plot_equity_curve(self):
        """Plot equity curve"""
        if not self.equity_curve:
            return
        
        fig, ax = plt.subplots(figsize=(16, 6))
        
        # Build equity curve for all time points
        equity_df = pd.DataFrame(self.equity_curve)
        if len(equity_df) == 0:
            return
        
        # Plot equity curve
        ax.plot(equity_df['time'], equity_df['equity'], label='Equity', 
               color='blue', linewidth=2)
        
        # Plot initial balance line
        ax.axhline(y=self.initial_balance, color='gray', linestyle='--', 
                  alpha=0.7, label='Initial Balance', linewidth=1)
        
        # Fill area above and below initial balance
        ax.fill_between(equity_df['time'], self.initial_balance, equity_df['equity'],
                       where=(equity_df['equity'] >= self.initial_balance),
                       alpha=0.3, color='green', label='Profit Zone')
        ax.fill_between(equity_df['time'], self.initial_balance, equity_df['equity'],
                       where=(equity_df['equity'] < self.initial_balance),
                       alpha=0.3, color='red', label='Loss Zone')
        
        ax.set_xlabel('Time', fontsize=12)
        ax.set_ylabel('Equity ($)', fontsize=12)
        ax.set_title(f'{self.symbol} - Equity Curve', fontsize=14, fontweight='bold')
        ax.legend(loc='best', fontsize=10)
        ax.grid(True, alpha=0.3)
        
        # Format x-axis dates
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        # Save chart
        chart_path = os.path.join(self.charts_dir, f'{self.symbol}_equity_curve.png')
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"   ✅ Saved: {chart_path}")
    
    def plot_trade_distribution(self, trades):
        """Plot trade distribution charts"""
        if not trades:
            return
        
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
        
        winning_trades = [t for t in trades if t.profit > 0]
        losing_trades = [t for t in trades if t.profit <= 0]
        
        # 1. Profit/Loss by Trade
        trade_nums = range(1, len(trades) + 1)
        profits = [t.profit for t in trades]
        colors = ['green' if p > 0 else 'red' for p in profits]
        ax1.bar(trade_nums, profits, color=colors, alpha=0.7)
        ax1.axhline(y=0, color='black', linestyle='-', linewidth=0.8)
        ax1.set_xlabel('Trade Number', fontsize=11)
        ax1.set_ylabel('Profit/Loss ($)', fontsize=11)
        ax1.set_title('Profit/Loss by Trade', fontsize=12, fontweight='bold')
        ax1.grid(True, alpha=0.3, axis='y')
        
        # 2. Win Rate Pie Chart
        if winning_trades or losing_trades:
            sizes = [len(winning_trades), len(losing_trades)]
            labels = [f'Wins\n{len(winning_trades)}', f'Losses\n{len(losing_trades)}']
            colors_pie = ['green', 'red']
            ax2.pie(sizes, labels=labels, colors=colors_pie, autopct='%1.1f%%', 
                   startangle=90, textprops={'fontsize': 11, 'fontweight': 'bold'})
            ax2.set_title('Win Rate Distribution', fontsize=12, fontweight='bold')
        
        # 3. Profit Distribution Histogram
        if profits:
            ax3.hist(profits, bins=20, color='blue', alpha=0.7, edgecolor='black')
            ax3.axvline(x=0, color='red', linestyle='--', linewidth=1.5, label='Break Even')
            ax3.set_xlabel('Profit/Loss ($)', fontsize=11)
            ax3.set_ylabel('Frequency', fontsize=11)
            ax3.set_title('Profit Distribution', fontsize=12, fontweight='bold')
            ax3.legend()
            ax3.grid(True, alpha=0.3, axis='y')
        
        # 4. Cumulative Profit
        cumulative_profit = np.cumsum(profits)
        ax4.plot(trade_nums, cumulative_profit, color='blue', linewidth=2, marker='o', markersize=3)
        ax4.axhline(y=0, color='black', linestyle='--', alpha=0.5)
        ax4.fill_between(trade_nums, 0, cumulative_profit, 
                        where=(cumulative_profit >= 0), alpha=0.3, color='green')
        ax4.fill_between(trade_nums, 0, cumulative_profit, 
                        where=(cumulative_profit < 0), alpha=0.3, color='red')
        ax4.set_xlabel('Trade Number', fontsize=11)
        ax4.set_ylabel('Cumulative Profit ($)', fontsize=11)
        ax4.set_title('Cumulative Profit Curve', fontsize=12, fontweight='bold')
        ax4.grid(True, alpha=0.3)
        
        plt.suptitle(f'{self.symbol} - Trade Analysis', fontsize=14, fontweight='bold', y=0.995)
        plt.tight_layout()
        
        # Save chart
        chart_path = os.path.join(self.charts_dir, f'{self.symbol}_trade_analysis.png')
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"   ✅ Saved: {chart_path}")


def main():
    """Main function to run backtest"""
    backtester = CCIStrategyBacktester()
    backtester.run_backtest()


if __name__ == "__main__":
    main()

