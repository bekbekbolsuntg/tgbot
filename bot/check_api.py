import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()
from services import servcul


async def main():
    async with aiohttp.ClientSession() as s:
        try:
            print("BALANCE:", await servcul.balance(s))
        except Exception as e:
            print("BALANCE ERROR:", repr(e))


asyncio.run(main())