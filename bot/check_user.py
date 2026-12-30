import asyncio
import hashlib
import os
import aiohttp
from dotenv import load_dotenv

load_dotenv()
BASE = "https://partners.servcul.com/CashdeskBotAPI"
H = os.getenv("SERVCUL_HASH")
CP = os.getenv("SERVCUL_CASHIERPASS")
CD = os.getenv("SERVCUL_CASHDESKID")


def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def md5(s): return hashlib.md5(s.encode()).hexdigest()


async def try_find(user_id, uid_in_a, uid_in_b, cd_field):
    a = sha(f"hash={H}&{uid_in_a}={user_id}&{cd_field}={CD}")
    b = md5(f"{uid_in_b}={user_id}&cashierpass={CP}&hash={H}")
    sign = sha(a + b)
    confirm = md5(f"{user_id}:{H}")
    url = f"{BASE}/Users/{user_id}?confirm={confirm}&cashdeskId={CD}"
    async with aiohttp.ClientSession() as s:
        async with s.get(url, headers={"sign": sign}) as r:
            return r.status, (await r.text())[:300]


async def main():
    user_id = 194948271748  # подставь реальный ID игрока
    variants = [
        ("userid", "userId", "cashdeskid"),
        ("userid", "userid", "cashdeskid"),
        ("userId", "userId", "cashdeskId"),
        ("userId", "userid", "cashdeskId"),
        ("userid", "userId", "cashdeskId"),
        ("userId", "userId", "cashdeskid"),
    ]
    for a_f, b_f, cd_f in variants:
        st, txt = await try_find(user_id, a_f, b_f, cd_f)
        print(f"a:{a_f} b:{b_f} cd:{cd_f} -> {st}: {txt}")
        if st != 401:
            print("  ^^^ этот вариант прошёл подпись")


asyncio.run(main())