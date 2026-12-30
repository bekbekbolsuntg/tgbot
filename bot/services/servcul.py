"""Клиент Servcul CashdeskBotAPI.

Документация: partners.servcul.com/CashdeskBotAPI
Креды берутся из .env:
    SERVCUL_HASH
    SERVCUL_CASHIERPASS
    SERVCUL_LOGIN
    SERVCUL_CASHDESKID

Особенности API (проверено эмпирически):
- find_user: подпись со строчными userid/cashdeskid в обеих частях
- ответы приходят в PascalCase (UserId, CurrencyId, Name, Summa, Success...)
- UserId=0 означает "игрок не найден"
"""
from __future__ import annotations

import hashlib
import logging
import os
from datetime import datetime, timezone

import aiohttp

BASE_URL = "https://partners.servcul.com/CashdeskBotAPI"
TIMEOUT = aiohttp.ClientTimeout(total=15)
RETRIES = 2  # повторы только на сетевые ошибки / 5xx

log = logging.getLogger(__name__)


class ServculError(Exception):
    """Ошибка обращения к API (сеть, 4xx, success=false)."""


def _cfg() -> dict:
    """Читаем .env каждый раз — удобно для тестов и горячей замены."""
    data = {
        "hash": os.getenv("SERVCUL_HASH", ""),
        "cashierpass": os.getenv("SERVCUL_CASHIERPASS", ""),
        "login": os.getenv("SERVCUL_LOGIN", ""),
        "cashdeskid": os.getenv("SERVCUL_CASHDESKID", ""),
    }
    missing = [k for k, v in data.items() if not v]
    if missing:
        raise ServculError(
            f"Не заданы переменные окружения: {', '.join('SERVCUL_' + m.upper() for m in missing)}"
        )
    return data


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _md5(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _confirm(user_or_cashdesk_id) -> str:
    """MD5(id:hash) — общий confirm для всех методов."""
    return _md5(f"{user_or_cashdesk_id}:{_cfg()['hash']}")


def _field(d: dict, *names):
    """Достаёт поле из ответа, игнорируя регистр (Summa/summa/SUMMA)."""
    for n in names:
        if n in d:
            return d[n]
    low = {k.lower(): v for k, v in d.items()}
    for n in names:
        if n.lower() in low:
            return low[n.lower()]
    return None


# ---------- Подписи (sign) ----------

def _sign_balance(dt: str) -> str:
    c = _cfg()
    a = _sha256(f"hash={c['hash']}&cashierpass={c['cashierpass']}&dt={dt}")
    b = _md5(f"dt={dt}&cashierpass={c['cashierpass']}&cashdeskid={c['cashdeskid']}")
    return _sha256(a + b)


def _sign_find_user(user_id) -> str:
    # Проверено: строчные userid/cashdeskid в обеих частях
    c = _cfg()
    a = _sha256(f"hash={c['hash']}&userid={user_id}&cashdeskid={c['cashdeskid']}")
    b = _md5(f"userid={user_id}&cashierpass={c['cashierpass']}&hash={c['hash']}")
    return _sha256(a + b)


def _sign_deposit(user_id, summa, lng: str) -> str:
    c = _cfg()
    a = _sha256(f"hash={c['hash']}&lng={lng}&userid={user_id}")
    b = _md5(f"summa={summa}&cashierpass={c['cashierpass']}&cashdeskid={c['cashdeskid']}")
    return _sha256(a + b)


def _sign_payout(user_id, code: str, lng: str) -> str:
    c = _cfg()
    a = _sha256(f"hash={c['hash']}&lng={lng}&userid={user_id}")
    b = _md5(f"code={code}&cashierpass={c['cashierpass']}&cashdeskid={c['cashdeskid']}")
    return _sha256(a + b)


# ---------- HTTP ----------

async def _request(session: aiohttp.ClientSession, method: str, url: str,
                   *, headers: dict | None = None, json_body: dict | None = None) -> dict:
    last_exc: Exception | None = None
    for attempt in range(RETRIES + 1):
        try:
            async with session.request(method, url, headers=headers, json=json_body, timeout=TIMEOUT) as resp:
                text = await resp.text()
                log.debug("Servcul %s %s -> %s %s", method, url, resp.status, text[:500])
                if resp.status >= 500:
                    raise aiohttp.ClientResponseError(
                        resp.request_info, resp.history, status=resp.status, message=text[:200])
                try:
                    data = await resp.json(content_type=None)
                except Exception:
                    data = {"raw": text}
                if resp.status >= 400:
                    raise ServculError(f"HTTP {resp.status}: {data}")
                return data
        except (aiohttp.ClientError, TimeoutError) as e:
            last_exc = e
            log.warning("Servcul попытка %s/%s: %s", attempt + 1, RETRIES + 1, e)
            if attempt < RETRIES:
                continue
    raise ServculError(f"Сеть недоступна: {last_exc}")


def _now_dt() -> str:
    """Формат dt: yyyy.MM.dd HH:mm:ss в UTC+0."""
    return datetime.now(timezone.utc).strftime("%Y.%m.%d %H:%M:%S")


# ---------- Публичные методы ----------

async def balance(session: aiohttp.ClientSession) -> dict:
    c = _cfg()
    dt = _now_dt()
    confirm = _confirm(c["cashdeskid"])
    url = f"{BASE_URL}/Cashdesk/{c['cashdeskid']}/Balance?confirm={confirm}&dt={dt}"
    return await _request(session, "GET", url, headers={"sign": _sign_balance(dt)})


async def find_user(session: aiohttp.ClientSession, user_id: int) -> dict:
    c = _cfg()
    confirm = _confirm(user_id)
    url = f"{BASE_URL}/Users/{user_id}?confirm={confirm}&cashdeskId={c['cashdeskid']}"
    return await _request(session, "GET", url, headers={"sign": _sign_find_user(user_id)})


async def deposit(session: aiohttp.ClientSession, user_id: int, summa,
                  lng: str = "ru") -> dict:
    c = _cfg()
    confirm = _confirm(user_id)
    body = {
        "cashdeskId": int(c["cashdeskid"]),
        "lng": lng,
        "summa": summa,
        "confirm": confirm,
    }
    url = f"{BASE_URL}/Deposit/{user_id}/Add"
    return await _request(session, "POST", url,
                          headers={"sign": _sign_deposit(user_id, summa, lng)}, json_body=body)


async def payout(session: aiohttp.ClientSession, user_id: int, code: str,
                 lng: str = "ru") -> dict:
    c = _cfg()
    confirm = _confirm(user_id)
    body = {
        "cashdeskId": int(c["cashdeskid"]),
        "lng": lng,
        "code": code,
        "confirm": confirm,
    }
    url = f"{BASE_URL}/Deposit/{user_id}/Payout"
    return await _request(session, "POST", url,
                          headers={"sign": _sign_payout(user_id, code, lng)}, json_body=body)


# ---------- Удобные обёртки для бота ----------

async def find_user_request(user_id: int) -> tuple[bool, dict | None, str, bool]:
    """Возвращает (найден, данные, текст_ошибки, это_ошибка_запроса).

    (True, dict, "", False)              — игрок найден
    (False, None, "Неверный ID", False)  — запрос прошёл, но игрока нет
    (False, None, "Ошибка запроса", True) — сеть/401/403/5xx/битый ответ
    """
    try:
        async with aiohttp.ClientSession() as s:
            r = await find_user(s, user_id)
    except ServculError as e:
        log.warning("find_user(%s): %s", user_id, e)
        return False, None, "Ошибка запроса", True

    # API отвечает PascalCase: {"UserId":..,"CurrencyId":..,"Name":".."}
    # UserId=0 (или отсутствует) — игрок не найден
    found_id = _field(r, "UserId", "userId")
    if found_id and int(found_id) > 0:
        return True, r, "", False
    return False, None, "Неверный ID", False


async def deposit_request(user_id: int, summa) -> tuple[bool, str]:
    """True + текст при успехе, False + причина при ошибке."""
    try:
        async with aiohttp.ClientSession() as s:
            r = await deposit(s, user_id, summa)
    except ServculError as e:
        return False, f"API недоступен: {e}"
    if not _field(r, "Success", "success"):
        msg = _field(r, "Message", "message") or "ошибка"
        code = _field(r, "MessageId", "messageId", "messageID") or "?"
        return False, f"{msg} (код {code})"
    return True, f"Зачислено {_field(r, 'Summa', 'summa') or summa}"


async def payout_request(user_id: int, code: str) -> tuple[bool, str]:
    try:
        async with aiohttp.ClientSession() as s:
            r = await payout(s, user_id, code)
    except ServculError as e:
        return False, f"API недоступен: {e}"
    if not _field(r, "Success", "success"):
        msg = _field(r, "Message", "message") or "ошибка"
        code_err = _field(r, "MessageId", "messageId", "messageID") or "?"
        return False, f"{msg} (код {code_err})"
    return True, f"Выплачено {_field(r, 'Summa', 'summa') or ''}"