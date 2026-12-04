import sqlite3
import tempfile
import unittest
import uuid
from pathlib import Path

from backend.conversations import Conversations
from backend.review_agent import previous_assessment
from test_review_agent import snapshot


class ConversationTests(unittest.TestCase):
    def test_persist_retry_and_mode_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "chat.sqlite3"
            db = sqlite3.connect(path)
            store = Conversations(db)
            conversation = store.create()
            request = str(uuid.uuid4())
            chart = snapshot()
            self.assertIs(store.reserve(conversation, request, "Assess", chart), False)
            self.assertIsNone(store.reserve(conversation, request, "Assess", chart))
            with self.assertRaises(ValueError):
                store.reserve(conversation, str(uuid.uuid4()), "Concurrent", chart)
            result = {"ok": True, "tool_results": [{
                "tool": "request_chart_assessment", "result": {
                    "ok": True, "decision": {"action": "hold", "probabilities": None},
                    "chart_time": chart.candles[-1].time,
                }}]}
            store.finish(request, result)
            self.assertEqual(store.reserve(conversation, request, "Assess", chart), result)
            with self.assertRaises(ValueError):
                store.reserve(conversation, request, "Different question", chart)
            history = store.turns(conversation)
            self.assertEqual(previous_assessment(chart, history)["decision"]["action"], "hold")
            other = chart.model_copy(update={"source": "live"})
            self.assertIsNone(previous_assessment(other, history))
            other_ticker = chart.model_copy(update={"symbol": "MSFT"})
            self.assertIsNone(previous_assessment(other_ticker, history))
            failed_turn = {"snapshot": chart.model_dump(mode="json", exclude={"image"}),
                           "result": {"tool_results": [{"tool": "request_chart_assessment",
                               "result": {"ok": False, "error": {"message": "Unavailable"}}}]}}
            self.assertEqual(previous_assessment(chart, history + [failed_turn]),
                             previous_assessment(chart, history))
            self.assertEqual(store.turns(store.create()), [])
            self.assertNotIn("image", history[0]["snapshot"])
            db.close()
            db = sqlite3.connect(path)
            store = Conversations(db)
            self.assertEqual(store.turns(conversation)[0]["result"], result)
            pending = str(uuid.uuid4())
            store.reserve(conversation, pending, "Pending", chart)
            db.close()
            db = sqlite3.connect(path)
            store = Conversations(db)
            self.assertEqual(store.turns(conversation)[-1]["result"]["error"]["type"], "Interrupted")
            db.close()


if __name__ == "__main__":
    unittest.main()
