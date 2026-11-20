"""Completed-bar SMA strategy and deterministic, next-open paper execution."""
from collections import deque
from decimal import Decimal


class MovingAverages:
    def __init__(self, short, long):
        if not 1 <= short < long <= 500:
            raise ValueError("Use whole-number windows with 1 <= short < long <= 500.")
        self.short = short
        self.long = long
        self.closes = deque(maxlen=long)
        self.side = 0

    def update(self, candle):
        row = {"time": candle["time"], "short": None, "long": None, "signal": None}
        if not candle.get("complete", True):
            return row
        self.closes.append(Decimal(str(candle["close"])))
        values = list(self.closes)
        short = sum(values[-self.short:]) / self.short if len(values) >= self.short else None
        long = sum(values) / self.long if len(values) == self.long else None
        row.update(short=float(short) if short is not None else None,
                   long=float(long) if long is not None else None)
        if long is not None:
            side = (short > long) - (short < long)
            if side:
                if self.side and side != self.side:
                    row["signal"] = "buy" if side > 0 else "sell"
                self.side = side
        return row


def indicators(candles, short, long):
    calculator = MovingAverages(short, long)
    return [calculator.update(candle) for candle in candles]


def as_of_close_history(candles, freeze_ticker, symbol="AAPL"):
    """Use only the observations received by each minute's closing boundary."""
    history = []
    fields = ("time", "open", "high", "low", "close", "volume", "complete")
    for candle in candles:
        if not candle["complete"]:
            continue
        cutoff = (candle["time"] + 60) * 1000
        frozen = freeze_ticker(symbol, cutoff)["bars"][-1]
        if not frozen["missing"]:
            history.append({field: frozen[field] for field in fields})
    return history


def backtest(candles, short, long, initial_cash=1000):
    calculator = MovingAverages(short, long)
    cash = Decimal(str(initial_cash))
    shares = 0
    cost = Decimal(0)
    realized = Decimal(0)
    orders, fills, equity, lines = [], [], [], []
    pending = None
    peak = cash
    drawdown = Decimal(0)
    for candle in candles:
        if not candle.get("complete", True):
            continue
        opening = Decimal(str(candle["open"]))
        close = Decimal(str(candle["close"]))
        if pending:
            quantity = int(cash // opening) if pending["side"] == "buy" else shares
            pending.update(quantity=quantity, status="filled" if quantity else "rejected",
                           reason=None if quantity else "Insufficient cash or no shares")
            if quantity:
                if pending["side"] == "buy":
                    cost = (cost * shares + opening * quantity) / (shares + quantity)
                    shares += quantity
                    cash -= opening * quantity
                else:
                    realized += quantity * (opening - cost)
                    cash += opening * quantity
                    shares -= quantity
                    if not shares:
                        cost = Decimal(0)
                fills.append({"order_id": pending["id"], "time": candle["time"],
                              "price": float(opening), "quantity": quantity,
                              "side": pending["side"]})
            pending = None
        line = calculator.update(candle)
        lines.append(line)
        if line["signal"]:
            pending = {"id": len(orders) + 1, "time": candle["time"],
                       "side": line["signal"], "status": "pending", "quantity": None,
                       "reason": "Waiting for next completed bar's open"}
            orders.append(pending)
        unrealized = shares * (close - cost)
        value = cash + shares * close
        peak = max(peak, value)
        drawdown = max(drawdown, (peak - value) / peak)
        equity.append({"time": candle["time"], "cash": float(cash), "shares": shares,
                       "price": float(close), "average_cost": float(cost),
                       "realized": float(realized), "unrealized": float(unrealized),
                       "equity": float(value), "total_pnl": float(realized + unrealized)})
    return {"indicators": lines, "orders": orders, "fills": fills, "history": equity,
            "summary": equity[-1] if equity else None,
            "return_percent": float((Decimal(str(equity[-1]["equity"])) -
                                      Decimal(str(initial_cash))) / Decimal(str(initial_cash)) * 100)
                              if equity else 0,
            "max_drawdown_percent": float(drawdown * 100)}
