"""Explicit mock-provider server for Part 3 browser tests. No external calls."""
import os
from unittest.mock import AsyncMock
from backend import paper_bot
import uvicorn
from test_part3 import decision

if __name__ == '__main__':
    os.environ['MARKET_OFFLINE']='1'
    os.environ['MARKET_DB']='data/part3-browser.sqlite3'
    os.environ['OPENAI_API_KEY']=''
    paper_bot.assess_chart=AsyncMock(return_value=decision('buy'))
    uvicorn.run('app:app',host='127.0.0.1',port=18778)
