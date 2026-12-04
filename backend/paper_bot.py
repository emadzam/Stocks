"""Persistent long-only paper account. No broker or real-order integration."""
import asyncio
import json
from decimal import Decimal

from .chart_review import ChartDecision, assess_chart
from .review_agent import ReviewContext, error_result
from .strategy import indicators


class PaperBot:
    def __init__(self, db):
        self.db = db
        self.lock = asyncio.Lock()
        self.epoch = 0
        db.execute('CREATE TABLE IF NOT EXISTS paper_bot (id INTEGER PRIMARY KEY, state TEXT NOT NULL)')
        db.commit()
        row = db.execute('SELECT state FROM paper_bot WHERE id=1').fetchone()
        self.state = json.loads(row[0]) if row else dict(cash=1000., shares=0,
            average_cost=0., realized=0., unrealized=0., equity=1000.,
            source=None, minutes=None, short=None, long=None, last_time=None,
            pending=None, fills=[], activity=[])

    def save(self):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO paper_bot VALUES (1, ?)', (json.dumps(self.state),))

    async def cycle(self, snapshot):
        epoch = self.epoch
        async with self.lock:
            if epoch != self.epoch:
                return dict(ok=False, stopped=True, account=self.state)
            s = self.state
            bars = [c.model_dump() for c in snapshot.candles if c.complete]
            if snapshot.symbol != 'AAPL' or not bars:
                raise ValueError('Use AAPL with at least one completed candle.')
            binding = (snapshot.source, snapshot.minutes, snapshot.short, snapshot.long)
            previous = (s['source'], s['minutes'], s['short'], s['long'])
            if s['source'] is not None and binding != previous:
                raise ValueError('Keep this account on the same data mode, interval and SMA windows. Restarting does not reset the account.')
            latest = bars[-1]
            if s['last_time'] is not None and latest['time'] <= s['last_time']:
                return dict(ok=True, duplicate=True, account=s)
            s.update(source=binding[0], minutes=binding[1], short=binding[2], long=binding[3])
            # Only a newly observed bar after the signal can fill a pending order.
            pending = s['pending']
            following = [b for b in bars if pending and b['time'] > pending['time']]
            if following:
                bar = following[0]
                price = Decimal(str(bar['open']))
                cash = Decimal(str(s['cash']))
                qty = int(cash // price) if pending['side'] == 'buy' else s['shares']
                if qty:
                    if pending['side'] == 'buy':
                        s['average_cost'] = float((Decimal(str(s['average_cost'])) * s['shares'] + price * qty) / (s['shares'] + qty))
                        s['shares'] += qty
                        cash -= price * qty
                    else:
                        s['realized'] += float((price - Decimal(str(s['average_cost']))) * qty)
                        cash += price * qty
                        s['shares'] = 0
                        s['average_cost'] = 0.
                    s['cash'] = float(cash)
                s['fills'].append(dict(**pending, fill_time=bar['time'], price=float(price), quantity=qty,
                    status='filled' if qty else 'rejected'))
                s['pending'] = None
            s['unrealized'] = s['shares'] * (latest['close'] - s['average_cost'])
            s['equity'] = s['cash'] + s['shares'] * latest['close']
            s['last_time'] = latest['time']
            # Persist time before awaiting: failures/repeated delivery cannot duplicate orders.
            self.save()
            signal = indicators(bars, snapshot.short, snapshot.long)[-1]['signal']
            row = dict(chart_time=latest['time'], snapshot_id=ReviewContext(snapshot).snapshot_id,
                captured_at=snapshot.captured_at.isoformat(), signal=signal, action='skipped', reason='')
            try:
                account = {k: s[k] for k in ('cash', 'shares', 'average_cost', 'realized', 'unrealized', 'equity')}
                result = await assess_chart(snapshot, account=account)
                result = ChartDecision.model_validate(result).model_dump()
                row['decision'] = result
                if epoch != self.epoch:
                    row.update(action='late', reason='Stop was pressed during the model request; no new order.')
                    s['activity'].append(row)
                    self.save()
                    return dict(ok=True, result=row, account=s)
                choice = result['action']
                if signal in ('buy', 'sell') and choice == signal and not s['pending'] and (
                    (choice == 'buy' and s['shares'] == 0) or (choice == 'sell' and s['shares'] > 0)):
                    s['pending'] = dict(side=choice, time=latest['time'], snapshot_id=row['snapshot_id'])
                    row.update(action='order queued', reason='AI agrees with confirmed SMA crossover; awaiting next available completed bar open.')
                else:
                    row['reason'] = 'No matching confirmed crossover, position constraint, HOLD/WAIT, or existing pending order.'
            except Exception as exc:
                row.update(error=error_result(exc), reason='Decision failed validation or provider unavailable; no new order.')
            s['activity'].append(row)
            self.save()
            return dict(ok='error' not in row, result=row, account=s)
