import websocket
import json
import requests
import time
from collections import deque, Counter

# -----------------------
# CONFIG
# -----------------------

DERIV_TOKEN = "zNX4738SuKg6B6O"
TELEGRAM_TOKEN = "8647877375:AAG9E80G1GmzHZYYlXt7PjVYzr6JPomtPEw"
CHAT_ID = "8501354741"

SYMBOL = "R_25"           # Volatility Index 25
BASE_STAKE = 1.5
stake = BASE_STAKE

TAKE_PROFIT = 20
STOP_LOSS = -15

MAX_LOSS_STREAK = 3
loss_streak = 0
profit = 0

digits = deque(maxlen=150)
last_trade_time = 0
COOLDOWN = 12  # seconds between trades


# -----------------------
# TELEGRAM
# -----------------------

def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg})
    except:
        pass


# -----------------------
# DIGIT ANALYSIS
# -----------------------

def digit_percent():
    counter = Counter(digits)
    perc = {}
    for i in range(10):
        perc[i] = (counter[i] / len(digits) * 100) if digits else 0
    return perc


def stable_digit(d):
    last20 = list(digits)[-20:]
    return last20.count(d) <= 2


# -----------------------
# TRADE
# -----------------------

def place_trade(digit):
    global stake, last_trade_time

    trade = {
        "buy": 1,
        "price": stake,
        "parameters": {
            "amount": stake,
            "basis": "stake",
            "contract_type": "DIGITMATCH",
            "currency": "USD",
            "duration": 1,
            "duration_unit": "t",
            "symbol": SYMBOL,
            "barrier": str(digit)
        }
    }

    ws.send(json.dumps(trade))
    last_trade_time = time.time()

    send_telegram(
        f"🚀 TRADE OPENED\n"
        f"Market: {SYMBOL}\n"
        f"Digit: {digit}\n"
        f"Stake: ${stake}\n"
        f"Profit: ${profit}\n"
        f"Loss streak: {loss_streak}"
    )


# -----------------------
# STRATEGY
# -----------------------

def strategy():
    global last_trade_time

    if len(digits) < 120:
        return

    if time.time() - last_trade_time < COOLDOWN:
        return

    perc = digit_percent()
    signals = []

    for digit, p in perc.items():
        score = 0

        if p < 8:
            score += 2
        if p < 6:
            score += 2
        if p < 5:
            score += 3
        if stable_digit(digit):
            score += 2

        if score >= 6:
            signals.append((digit, score, p))

    if signals:
        signals.sort(key=lambda x: x[1], reverse=True)
        digit, score, freq = signals[0]

        send_telegram(
            f"📊 SIGNAL\n"
            f"Market: {SYMBOL}\n"
            f"Digit: {digit}\n"
            f"Score: {score}\n"
            f"Frequency: {freq:.2f}%"
        )

        place_trade(digit)


# -----------------------
# RESULT HANDLER
# -----------------------

def handle_result(win):
    global stake, loss_streak, profit

    if win:
        profit += stake
        stake = BASE_STAKE
        loss_streak = 0
        send_telegram(f"✅ WIN\nProfit: ${profit}")

    else:
        profit -= stake
        loss_streak += 1
        stake *= 2
        send_telegram(f"❌ LOSS\nLoss streak: {loss_streak}")

    if loss_streak >= MAX_LOSS_STREAK:
        send_telegram("🛑 Bot stopped (3 losses)")
        exit()

    if profit >= TAKE_PROFIT:
        send_telegram("🎯 Take profit reached")
        exit()

    if profit <= STOP_LOSS:
        send_telegram("⚠️ Stop loss reached")
        exit()


# -----------------------
# WEBSOCKET EVENTS
# -----------------------

def on_message(ws, message):
    data = json.loads(message)

    if "tick" in data:
        price = data["tick"]["quote"]
        digit = int(str(price)[-1])
        digits.append(digit)
        strategy()


def on_open(ws):
    auth = {"authorize": DERIV_TOKEN}
    ws.send(json.dumps(auth))

    tick = {"ticks": SYMBOL}
    ws.send(json.dumps(tick))

    send_telegram("🤖 Bot started on Volatility 25")


# -----------------------
# START BOT
# -----------------------

ws = websocket.WebSocketApp(
    "wss://ws.derivws.com/websockets/v3",
    on_message=on_message
)

ws.on_open = on_open
ws.run_forever()
