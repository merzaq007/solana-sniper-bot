import asyncio
import websockets
import json
import requests
import logging

# ===== CONFIG =====
HELIUS_API_KEY = "c93d1e1c-62fd-48d4-a6db-286eec5f35a5"
BIRDEYE_API_KEY = "dd2ebc6801d64965ac708a0b4834921c"
TELEGRAM_BOT_TOKEN = "8313200096:AAGnjhfBgIXhSzILKMsNxDlLyCu1u9kQpP8"
TELEGRAM_CHAT_ID = "7416266613"
MIN_LIQUIDITY_SOL = 7.0
# ==================

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


def send_telegram_message(message):
    """Send alert to Telegram"""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message}
    try:
        requests.post(url, json=payload)
    except Exception as e:
        logging.error(f"Failed to send Telegram message: {e}")


def get_token_liquidity(token_address):
    """Check token liquidity using Birdeye API"""
    url = f"https://public-api.birdeye.so/defi/token_overview?address={token_address}&chain=solana"
    headers = {"X-API-KEY": BIRDEYE_API_KEY}
    try:
        resp = requests.get(url, headers=headers).json()
        liquidity_usd = resp.get("data", {}).get("liquidity", 0)
        sol_price = get_sol_price()
        liquidity_sol = liquidity_usd / sol_price if sol_price > 0 else 0
        return liquidity_sol
    except Exception as e:
        logging.error(f"Error fetching liquidity: {e}")
        return 0


def get_sol_price():
    """Get current SOL price from Birdeye"""
    url = "https://public-api.birdeye.so/public/price?address=So11111111111111111111111111111111111111112&chain=solana"
    headers = {"X-API-KEY": BIRDEYE_API_KEY}
    try:
        resp = requests.get(url, headers=headers).json()
        return resp.get("data", {}).get("value", 0)
    except Exception as e:
        logging.error(f"Error fetching SOL price: {e}")
        return 0


async def listen_to_helius():
    """Listen to Helius WS for liquidity add events"""
    url = f"wss://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}"
    async with websockets.connect(url) as ws:
        logging.info(f"Connecting to Helius WS: {url}")

        # Subscribe to token events
        subscribe_msg = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "logsSubscribe",
            "params": [
                {
                    "mentions": [],  # Listen to all logs
                    "commitment": "finalized"
                },
                {"encoding": "jsonParsed"}
            ]
        }
        await ws.send(json.dumps(subscribe_msg))
        logging.info("Subscribed to Helius token events.")

        while True:
            try:
                msg = await ws.recv()
                data = json.loads(msg)

                # Extract token address (mint) if possible
                token_address = extract_token_address(data)
                if not token_address:
                    continue

                # Check liquidity
                liquidity_sol = get_token_liquidity(token_address)
                if liquidity_sol >= MIN_LIQUIDITY_SOL:
                    logging.info(f"New token with liquidity {liquidity_sol:.2f} SOL: {token_address}")
                    send_telegram_message(f"🚀 New token detected!\nMint: {token_address}\nLiquidity: {liquidity_sol:.2f} SOL")
            except Exception as e:
                logging.error(f"Error in WS loop: {e}")
                await asyncio.sleep(3)


def extract_token_address(data):
    """Extract token mint address from Helius event data"""
    try:
        logs = json.dumps(data)
        # Very basic extraction - you can improve this based on actual event structure
        if "mint" in logs:
            parts = logs.split('"mint":"')
            if len(parts) > 1:
                return parts[1].split('"')[0]
    except:
        pass
    return None


if __name__ == "__main__":
    logging.info(f"Starting Helius -> Birdeye -> Telegram sniper (liquidity >= {MIN_LIQUIDITY_SOL:.3f} SOL)")
    asyncio.run(listen_to_helius())
