"""
MetaTrader 5 Data Downloader
Downloads historical candle data for specified symbols and timeframe, saves to CSV files.

NO CREDENTIALS NEEDED:
- Just make sure MetaTrader 5 terminal is open
- The script will connect to the open terminal and download data
- No login required!
"""

import os
import MetaTrader5 as mt5
from dotenv import load_dotenv
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

# Load .env file for optional DATA_* settings (NOT for credentials - no credentials needed!)
load_dotenv()

# ============================================================================
# CONFIGURATION SECTION - EASY TO EDIT PARAMETERS
# ============================================================================

CONFIG = {
    # Symbols to download (can add multiple symbols)
    'SYMBOLS': ['XAUUSD'] ,  # Add more symbols as needed
    
    # Timeframe in minutes
    # Options: 1 (M1), 5 (M5), 15 (M15), 30 (M30), 60 (H1), 240 (H4), 1440 (D1)
    'TIMEFRAME': 60,  # Change this to your preferred timeframe
    
    # Number of candles to download
    'CANDLE_COUNT': 1000000,  # Adjust based on your needs (e.g., 1000 for M5, 500 for H1)
    
    # Output directory for CSV files
    'OUTPUT_DIR': 'data',  # CSV files will be saved in this folder
}


class MT5DataDownloader:
    """MetaTrader 5 Data Downloader Class"""
    
    def __init__(self):
        """Initialize the downloader - no credentials needed if MT5 terminal is open"""
        # Optional: path to MT5 terminal (if not in default location)
        self.path = os.getenv('MT5_PATH', '')
        
        # Configuration - .env file overrides CONFIG dict
        self.symbols = os.getenv('DATA_SYMBOLS', '').split(',') if os.getenv('DATA_SYMBOLS') else CONFIG['SYMBOLS']
        self.symbols = [s.strip() for s in self.symbols if s.strip()]  # Clean up symbols
        
        self.timeframe = int(os.getenv('DATA_TIMEFRAME', str(CONFIG['TIMEFRAME'])))
        self.candle_count = int(os.getenv('DATA_CANDLE_COUNT', str(CONFIG['CANDLE_COUNT'])))
        self.output_dir = os.getenv('DATA_OUTPUT_DIR', CONFIG['OUTPUT_DIR'])
        
        self.connected = False
        
    def connect(self):
        """Connect to MetaTrader 5 terminal (no login required if terminal is already open)"""
        try:
            print("Connecting to MetaTrader 5 terminal...")
            
            # Initialize MT5 connection (works if terminal is already open)
            if self.path:
                if not mt5.initialize(path=self.path):
                    print(f"❌ Failed to initialize MT5")
                    print(f"   Error code: {mt5.last_error()}")
                    print(f"   Make sure MetaTrader 5 terminal is open!")
                    return False
            else:
                if not mt5.initialize():
                    print(f"❌ Failed to initialize MT5")
                    print(f"   Error code: {mt5.last_error()}")
                    print(f"   Make sure MetaTrader 5 terminal is open!")
                    return False
            
            # Check if we can access market data
            # We don't need to login - just need the terminal to be running
            terminal_info = mt5.terminal_info()
            if terminal_info is None:
                print("❌ Cannot access MT5 terminal info")
                print("   Make sure MetaTrader 5 terminal is open!")
                mt5.shutdown()
                return False
            
            self.connected = True
            
            print(f"✅ Connected to MetaTrader 5 terminal")
            print(f"   Terminal: {terminal_info.name}")
            print(f"   Build: {terminal_info.build}")
            print(f"   Path: {terminal_info.path}")
            
            # Try to get account info (optional - only if logged in)
            account_info = mt5.account_info()
            if account_info:
                print(f"   Account: {account_info.login} ({account_info.server})")
            else:
                print(f"   Note: Not logged in (this is okay for data download)")
            print()
            
            return True
            
        except Exception as e:
            print(f"❌ Error connecting to MT5: {e}")
            print(f"   Make sure MetaTrader 5 terminal is open!")
            return False
    
    def disconnect(self):
        """Disconnect from MetaTrader 5 terminal"""
        if self.connected:
            mt5.shutdown()
            self.connected = False
            print("\nDisconnected from MetaTrader 5")
    
    def get_timeframe_name(self, timeframe):
        """Get timeframe name from minutes"""
        tf_map = {
            1: "M1",
            5: "M5",
            15: "M15",
            30: "M30",
            60: "H1",
            240: "H4",
            1440: "D1"
        }
        return tf_map.get(timeframe, f"M{timeframe}")
    
    def get_mt5_timeframe(self, timeframe):
        """Convert timeframe minutes to MT5 constant"""
        tf_map = {
            1: mt5.TIMEFRAME_M1,
            5: mt5.TIMEFRAME_M5,
            15: mt5.TIMEFRAME_M15,
            30: mt5.TIMEFRAME_M30,
            60: mt5.TIMEFRAME_H1,
            240: mt5.TIMEFRAME_H4,
            1440: mt5.TIMEFRAME_D1
        }
        return tf_map.get(timeframe, mt5.TIMEFRAME_M5)
    
    def download_symbol_data(self, symbol, timeframe, count):
        """
        Download historical data for a symbol
        
        Parameters:
        - symbol: Trading symbol (e.g., "EURUSD")
        - timeframe: Timeframe in minutes
        - count: Number of candles to download
        
        Returns:
        - DataFrame with candle data or None if failed
        """
        if not self.connected:
            print(f"Not connected to MT5. Cannot download {symbol}")
            return None
        
        print(f"Downloading {symbol} data...")
        
        # Convert timeframe to MT5 constant
        mt5_tf = self.get_mt5_timeframe(timeframe)
        
        # Check if symbol exists
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            print(f"❌ Symbol {symbol} not found")
            print(f"   Checking available symbols...")
            
            # Try to find similar symbols
            all_symbols = mt5.symbols_get()
            if all_symbols is not None:
                similar = [s.name for s in all_symbols if 'EUR' in s.name and 'USD' in s.name]
                if similar:
                    print(f"   Found similar symbols: {similar[:5]}")
                    print(f"   Tip: Try using one of these symbols instead")
            
            return None
        
        print(f"  Symbol found: {symbol} ({symbol_info.description if symbol_info.description else 'N/A'})")
        
        # Enable symbol if not enabled
        if not symbol_info.visible:
            print(f"  Symbol {symbol} is not visible, trying to enable...")
            if not mt5.symbol_select(symbol, True):
                print(f"❌ Failed to enable {symbol}")
                print(f"   Try adding {symbol} to Market Watch in MT5 terminal manually")
                return None
            else:
                print(f"  ✅ Symbol {symbol} enabled")
        else:
            print(f"  ✅ Symbol {symbol} is already enabled")
        
        try:
            # Try to download rates - first check how many are available
            print(f"  Checking available data for {symbol}...")
            
            # Try downloading rates
            rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
            
            if rates is None:
                error_code = mt5.last_error()
                print(f"  ❌ Error code: {error_code}")
                
                # Try with smaller count if initial request failed
                print(f"  Trying with smaller count...")
                for test_count in [10000, 5000, 1000, 500]:
                    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, test_count)
                    if rates is not None and len(rates) > 0:
                        print(f"  ✅ Found {len(rates)} available candles (requested {count})")
                        break
                
                if rates is None or len(rates) == 0:
                    # Try alternative method - copy_rates_range
                    print(f"  Trying alternative download method...")
                    from datetime import datetime, timedelta
                    
                    # Try last 30 days
                    date_to = datetime.now()
                    date_from = date_to - timedelta(days=30)
                    
                    rates = mt5.copy_rates_range(symbol, mt5_tf, date_from, date_to)
                    
                    if rates is None or len(rates) == 0:
                        error_code = mt5.last_error()
                        print(f"❌ Failed to get rates for {symbol}")
                        print(f"   Error code: {error_code}")
                        print(f"   Error description: {mt5.last_error()}")
                        print(f"   Tip: Make sure the symbol is available in Market Watch")
                        print(f"   Tip: Check if you have historical data for this timeframe")
                        return None
            
            if len(rates) == 0:
                print(f"❌ No historical data available for {symbol}")
                return None
            
            # Convert to DataFrame
            df = pd.DataFrame(rates)
            
            # Convert time to datetime
            df['time'] = pd.to_datetime(df['time'], unit='s')
            
            # Rename columns for better readability
            df.columns = ['Time', 'Open', 'High', 'Low', 'Close', 'Tick_Volume', 'Spread', 'Real_Volume']
            
            # Reorder columns
            df = df[['Time', 'Open', 'High', 'Low', 'Close', 'Tick_Volume', 'Spread', 'Real_Volume']]
            
            print(f"  ✅ Downloaded {len(df)} candles")
            print(f"     Date range: {df['Time'].min()} to {df['Time'].max()}")
            
            return df
            
        except Exception as e:
            print(f"❌ Error downloading {symbol}: {e}")
            return None
    
    def save_to_csv(self, df, symbol, timeframe):
        """
        Save DataFrame to CSV file
        
        Parameters:
        - df: DataFrame with candle data
        - symbol: Trading symbol
        - timeframe: Timeframe in minutes
        
        Returns:
        - Path to saved file or None if failed
        """
        try:
            # Create output directory if it doesn't exist
            if not os.path.exists(self.output_dir):
                os.makedirs(self.output_dir)
                print(f"Created directory: {self.output_dir}")
            
            # Get timeframe name
            tf_name = self.get_timeframe_name(timeframe)
            
            # Create filename: SYMBOL_TIMEFRAME_YYYYMMDD.csv
            date_str = datetime.now().strftime("%Y%m%d")
            filename = f"{symbol}_{tf_name}_{date_str}.csv"
            filepath = os.path.join(self.output_dir, filename)
            
            # Save to CSV
            df.to_csv(filepath, index=False)
            
            print(f"  ✅ Saved to: {filepath}")
            print(f"     File size: {os.path.getsize(filepath) / 1024:.2f} KB")
            
            return filepath
            
        except Exception as e:
            print(f"❌ Error saving CSV for {symbol}: {e}")
            return None
    
    def download_all(self):
        """Download data for all configured symbols"""
        if not self.connect():
            print("Failed to connect to MT5")
            return
        
        try:
            tf_name = self.get_timeframe_name(self.timeframe)
            print("="*60)
            print(f"MT5 DATA DOWNLOADER")
            print("="*60)
            print(f"Timeframe: {tf_name} ({self.timeframe} minutes)")
            print(f"Candles per symbol: {self.candle_count}")
            print(f"Symbols: {', '.join(self.symbols)}")
            print(f"Output directory: {self.output_dir}")
            print("="*60)
            print()
            
            success_count = 0
            failed_symbols = []
            
            # Download data for each symbol
            for symbol in self.symbols:
                print(f"\n[{success_count + 1}/{len(self.symbols)}] Processing {symbol}...")
                
                # Download data
                df = self.download_symbol_data(symbol, self.timeframe, self.candle_count)
                
                if df is not None:
                    # Save to CSV
                    filepath = self.save_to_csv(df, symbol, self.timeframe)
                    
                    if filepath:
                        success_count += 1
                    else:
                        failed_symbols.append(symbol)
                else:
                    failed_symbols.append(symbol)
            
            # Summary
            print("\n" + "="*60)
            print("DOWNLOAD SUMMARY")
            print("="*60)
            print(f"✅ Successfully downloaded: {success_count}/{len(self.symbols)} symbols")
            
            if failed_symbols:
                print(f"❌ Failed symbols: {', '.join(failed_symbols)}")
            
            print(f"📁 Files saved in: {os.path.abspath(self.output_dir)}")
            print("="*60)
            
        except Exception as e:
            print(f"Fatal error: {e}")
        finally:
            self.disconnect()


def main():
    """Main function to run the data downloader"""
    downloader = MT5DataDownloader()
    downloader.download_all()


if __name__ == "__main__":
    main()

