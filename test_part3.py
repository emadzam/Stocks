import asyncio
import os
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend.chart_review import ChartSnapshot
from backend.paper_bot import PaperBot
from backend.voice import VoiceOffer, create_voice
from test_review_agent import png_url


def chart(closes):
    bars = [dict(time=1796304600+i*60, open=(closes[i-1] if i else c),
        high=max(closes[i-1] if i else c,c),low=min(closes[i-1] if i else c,c),
        close=c,volume=None,complete=True) for i,c in enumerate(closes)]
    return ChartSnapshot(image=png_url(),captured_at='2026-12-03T15:00:00Z',
        source='sample',symbol='AAPL',minutes=1,short=2,long=3,candles=bars)


def decision(action):
    return dict(action=action,explanation='MOCK provider for deterministic tests.',
        limitations=['Synthetic fixture.'],probabilities={k:float(k==action) for k in ('buy','sell','hold','wait')})


class Part3Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.bot=PaperBot(self.db)

    def tearDown(self):
        self.db.close()

    async def test_confirmed_sma_ai_next_open_and_persistence(self):
        # Hand reference: SMA short16/long13 upward; short4/long9 downward.
        with patch('backend.paper_bot.assess_chart',new=AsyncMock(return_value=decision('buy'))) as api:
            first=await self.bot.cycle(chart([13,10,7,13,19]))
            self.assertEqual(first['result']['signal'],'buy')
            self.assertEqual(first['account']['shares'],0)
            self.assertEqual(first['account']['pending']['side'],'buy')
            await self.bot.cycle(chart([13,10,7,13,19]))
            self.assertEqual(api.await_count,1)
            self.assertEqual(api.call_args.kwargs['account']['cash'],1000)
        with patch('backend.paper_bot.assess_chart',new=AsyncMock(return_value=decision('sell'))):
            second=await self.bot.cycle(chart([13,10,7,13,19,7,1]))
            self.assertEqual(second['account']['fills'][0]['price'],19)
            self.assertEqual(second['account']['shares'],52)
            self.assertEqual(second['account']['pending']['side'],'sell')
        with patch('backend.paper_bot.assess_chart',new=AsyncMock(return_value=decision('wait'))):
            third=await self.bot.cycle(chart([13,10,7,13,19,7,1,10]))
            self.assertEqual(third['account']['shares'],0)
            self.assertEqual(third['account']['cash'],64)
            self.assertEqual(third['account']['realized'],-936)
            self.assertEqual(third['result']['action'],'skipped')
        self.assertEqual(PaperBot(self.db).state,self.bot.state)
        with self.assertRaises(ValueError):
            await self.bot.cycle(chart([13,10,7,13,19]).model_copy(update={'source':'replay'}))

    async def test_invalid_provider_and_unfinished_never_queue(self):
        bad=decision('buy');bad['probabilities']['buy']=3
        with patch('backend.paper_bot.assess_chart',new=AsyncMock(return_value=bad)):
            result=await self.bot.cycle(chart([13,10,7,13,19]))
        self.assertFalse(result['ok']);self.assertIsNone(self.bot.state['pending'])
        with patch('backend.paper_bot.assess_chart',new=AsyncMock(side_effect=RuntimeError('Provider unavailable'))):
            result=await self.bot.cycle(chart([13,10,7,13,19,7]))
        self.assertFalse(result['ok']);self.assertIsNone(self.bot.state['pending'])
        incomplete=chart([13,10,7,13,19])
        incomplete=incomplete.model_copy(update={'candles':tuple(
            c.model_copy(update={'complete':False}) if i==4 else c for i,c in enumerate(incomplete.candles))})
        fresh=PaperBot(sqlite3.connect(':memory:'))
        with patch('backend.paper_bot.assess_chart',new=AsyncMock(return_value=decision('buy'))):
            result=await fresh.cycle(incomplete)
        self.assertIsNone(result['result']['signal']);self.assertIsNone(fresh.state['pending'])

    async def test_slow_stop_discards_new_order_and_duplicate_delivery(self):
        entered=asyncio.Event();release=asyncio.Event()
        async def slow(*args,**kwargs):
            entered.set();await release.wait();return decision('buy')
        with patch('backend.paper_bot.assess_chart',new=slow):
            task=asyncio.create_task(self.bot.cycle(chart([13,10,7,13,19])))
            await entered.wait();self.bot.epoch+=1;release.set()
            result=await task
        self.assertEqual(result['result']['action'],'late')
        self.assertIsNone(self.bot.state['pending'])
        retry=await self.bot.cycle(chart([13,10,7,13,19]))
        self.assertTrue(retry['duplicate'])

    async def test_voice_sdk_offer_context_and_failure(self):
        client=SimpleNamespace(realtime=SimpleNamespace(calls=SimpleNamespace(
            create=AsyncMock(return_value=SimpleNamespace(text='v=0\r\nanswer')))))
        offer=VoiceOffer(sdp='v=0\r\no=browser',snapshot=chart([13,10,7]))
        answer=await create_voice(offer,{'cash':1000,'shares':0},client=client)
        self.assertTrue(answer.startswith('v=0'))
        args=client.realtime.calls.create.call_args.kwargs
        self.assertEqual(args['sdp'],offer.sdp)
        self.assertIn('frozen start-of-call',args['session']['instructions'])
        self.assertIn('Speak English by default',args['session']['instructions'])
        self.assertNotIn('data:image',args['session']['instructions'])
        with patch.dict(os.environ,{'OPENAI_API_KEY':''}):
            with self.assertRaisesRegex(RuntimeError,'not configured'):
                await create_voice(offer,{})
