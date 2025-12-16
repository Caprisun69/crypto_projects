import asyncio
import aiohttp
from web3 import Web3
from datetime import datetime
import json
import re

# Configuration
INFURA_URL = "https://mainnet.infura.io/v3/a3586a45b2b641c1a3bee5e666a0e5a0"
TELEGRAM_BOT_TOKEN = "YOUR_BOT_TOKEN"
TELEGRAM_CHAT_ID = "YOUR_CHAT_ID"

# Uniswap V2 Factory address
UNISWAP_V2_FACTORY = "0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f"

# Uniswap V2 Factory ABI (PairCreated event)
FACTORY_ABI = json.loads('''[
    {
        "anonymous": false,
        "inputs": [
            {"indexed": true, "name": "token0", "type": "address"},
            {"indexed": true, "name": "token1", "type": "address"},
            {"indexed": false, "name": "pair", "type": "address"},
            {"indexed": false, "name": "", "type": "uint256"}
        ],
        "name": "PairCreated",
        "type": "event"
    }
]''')

# ERC20 ABI for basic token info
ERC20_ABI = json.loads('''[
    {"constant": true, "inputs": [], "name": "name", "outputs": [{"name": "", "type": "string"}], "type": "function"},
    {"constant": true, "inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "type": "function"},
    {"constant": true, "inputs": [], "name": "decimals", "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
    {"constant": true, "inputs": [], "name": "totalSupply", "outputs": [{"name": "", "type": "uint256"}], "type": "function"}
]''')

class TokenScanner:
    def __init__(self):
        self.w3 = Web3(Web3.HTTPProvider(INFURA_URL))
        self.factory_contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(UNISWAP_V2_FACTORY),
            abi=FACTORY_ABI
        )
        self.session = None
        
    async def send_telegram_message(self, message):
        """Send alert to Telegram group"""
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        
        if not self.session:
            self.session = aiohttp.ClientSession()
            
        try:
            async with self.session.post(url, json=payload) as response:
                if response.status == 200:
                    print("✓ Telegram alert sent")
                else:
                    print(f"✗ Telegram error: {response.status}")
        except Exception as e:
            print(f"✗ Telegram send error: {e}")
    
    def get_token_info(self, token_address):
        """Get basic token information"""
        try:
            token_contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(token_address),
                abi=ERC20_ABI
            )
            
            name = token_contract.functions.name().call()
            symbol = token_contract.functions.symbol().call()
            decimals = token_contract.functions.decimals().call()
            total_supply = token_contract.functions.totalSupply().call()
            
            return {
                "name": name,
                "symbol": symbol,
                "decimals": decimals,
                "total_supply": total_supply
            }
        except Exception as e:
            print(f"Error getting token info: {e}")
            return None
    
    async def check_contract_verified(self, address):
        """Check if contract is verified on Etherscan"""
        url = f"https://api.etherscan.io/api"
        params = {
            "module": "contract",
            "action": "getsourcecode",
            "address": address,
            "apikey": "FKZFCUWB4I1FVDZVAP82NIC7D3YSVX75AJ"
        }
        
        try:
            if not self.session:
                self.session = aiohttp.ClientSession()
                
            async with self.session.get(url, params=params) as response:
                data = await response.json()
                if data["status"] == "1" and data["result"][0]["SourceCode"]:
                    return True, data["result"][0]["SourceCode"]
        except Exception as e:
            print(f"Error checking verification: {e}")
        
        return False, ""
    
    def is_memecoin(self, name, symbol, source_code=""):
        """Basic memecoin detection"""
        # Common memecoin keywords
        meme_keywords = [
            "doge", "shib", "inu", "moon", "safe", "elon", 
            "floki", "pepe", "wojak", "chad", "rocket", "baby",
            "mini", "pump", "gem", "x100", "lambo"
        ]
        
        name_lower = name.lower()
        symbol_lower = symbol.lower()
        
        # Check for meme keywords
        for keyword in meme_keywords:
            if keyword in name_lower or keyword in symbol_lower:
                return True
        
        # Check for utility indicators in source code
        if source_code:
            utility_indicators = [
                "governance", "staking", "reward", "vault",
                "lending", "liquidity", "yield", "farming"
            ]
            
            source_lower = source_code.lower()
            utility_count = sum(1 for indicator in utility_indicators if indicator in source_lower)
            
            # If multiple utility indicators, likely not a memecoin
            if utility_count >= 2:
                return False
        
        return False
    
    async def check_token_taxes(self, token_address, pair_address):
        """
        Simplified tax check - would need more sophisticated implementation
        This is a placeholder that returns estimated values
        """
        # In production, you'd simulate buy/sell transactions
        # and compare input vs output amounts to calculate actual taxes
        
        # For now, return placeholder values
        # You'd need to implement actual simulation logic here
        return {"buy_tax": 0, "sell_tax": 0}  # Placeholder
    
    async def analyze_new_token(self, token_address, pair_address):
        """Analyze a newly created token"""
        print(f"\n🔍 Analyzing new token: {token_address}")
        
        # Get token info
        token_info = self.get_token_info(token_address)
        if not token_info:
            print("✗ Could not fetch token info")
            return
        
        print(f"Token: {token_info['name']} ({token_info['symbol']})")
        
        # Check if memecoin
        verified, source_code = await self.check_contract_verified(token_address)
        
        if self.is_memecoin(token_info['name'], token_info['symbol'], source_code):
            print("✗ Detected as memecoin - skipping")
            return
        
        # Check taxes
        taxes = await self.check_token_taxes(token_address, pair_address)
        
        if taxes['buy_tax'] > 5 or taxes['sell_tax'] > 5:
            print(f"✗ High taxes detected: Buy {taxes['buy_tax']}% / Sell {taxes['sell_tax']}%")
            return
        
        # Passed all filters - send alert
        print("✓ Token passed filters!")
        
        # Output to terminal instead of Telegram
        print("\n" + "="*60)
        print("🚀 NEW TECH TOKEN DETECTED!")
        print("="*60)
        print(f"Name:      {token_info['name']}")
        print(f"Symbol:    {token_info['symbol']}")
        print(f"Contract:  {token_address}")
        print(f"Buy Tax:   {taxes['buy_tax']}%")
        print(f"Sell Tax:  {taxes['sell_tax']}%")
        print(f"Verified:  {'✓ Yes' if verified else '✗ No'}")
        print(f"\nEtherscan: https://etherscan.io/address/{token_address}")
        print(f"Uniswap:   https://app.uniswap.org/#/tokens/ethereum/{token_address}")
        print(f"Time:      {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print("="*60 + "\n")
        
        # Telegram disabled for now
        # await self.send_telegram_message(message)
    
    async def monitor_new_pairs(self):
        """Monitor blockchain for new pair creation events"""
        print("🔥 Starting Ethereum token scanner...")
        print(f"Monitoring Uniswap V2 Factory: {UNISWAP_V2_FACTORY}")
        
        # Get the latest block
        latest_block = self.w3.eth.block_number
        print(f"Starting from block: {latest_block}\n")
        
        while True:
            try:
                current_block = self.w3.eth.block_number
                
                if current_block > latest_block:
                    print(f"📦 Scanning blocks {latest_block + 1} to {current_block}")
                    
                    # Get PairCreated events
                    events = self.factory_contract.events.PairCreated.get_logs(
                        from_block=latest_block + 1,
                        to_block=current_block
                    )
                    
                    for event in events:
                        token0 = event['args']['token0']
                        token1 = event['args']['token1']
                        pair = event['args']['pair']
                        
                        # WETH address
                        WETH = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
                        
                        # Determine which token is the new token (not WETH)
                        new_token = token0 if token1.lower() == WETH.lower() else token1
                        
                        # Analyze the new token
                        await self.analyze_new_token(new_token, pair)
                    
                    latest_block = current_block
                
                # Wait before checking again
                await asyncio.sleep(12)  # Check every ~12 seconds (1 block time)
                
            except Exception as e:
                print(f"Error in monitoring loop: {e}")
                await asyncio.sleep(12)
    
    async def close(self):
        """Cleanup"""
        if self.session:
            await self.session.close()

async def main():
    scanner = TokenScanner()
    try:
        await scanner.monitor_new_pairs()
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down scanner...")
    finally:
        await scanner.close()

if __name__ == "__main__":
    asyncio.run(main())