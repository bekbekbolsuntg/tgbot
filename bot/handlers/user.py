import asyncio
import logging
import os
import random
from pathlib import Path

from aiogram import html
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

import constants
from bot.database import database
from bot.handlers.main import BotState
from bot.keyboards import buttons
from bot.services import servcul

# Один активный таймер на чат
_timers: dict[int, asyncio.Task] = {}

WAIT_TEXT = "<tg-emoji emoji-id='5312212278374861302'>🐬</tg-emoji> Ждём оплату... Осталось {}:{:02d}"

IMG_DIR = Path(__file__).resolve().parents[1] / "images"

ID_CAPTIONS = {
    1: "<tg-emoji emoji-id='5877465816030515018'>🔗</tg-emoji> Введите ID (номер счёта) <tg-emoji emoji-id='5296459734197503138'>✅</tg-emoji>",
    2: "<tg-emoji emoji-id='5877465816030515018'>🔗</tg-emoji> Введите ID аккаунта <tg-emoji emoji-id='5296381187835594597'>✅</tg-emoji>",
    3: "<tg-emoji emoji-id='5877465816030515018'>🔗</tg-emoji> Введите ID (номер счёта) <tg-emoji emoji-id='5257969358277222885'>🗝</tg-emoji>",
}


def _id_caption(service_id: int) -> str:
    return ID_CAPTIONS.get(service_id, "Введите ID")


def _id_photo(service_id: int):
    """Ищет bot/images/id_{service_id}.{jpg,jpeg,png,webp}."""
    for ext in ("jpg", "jpeg", "png", "webp"):
        p = IMG_DIR / f"id_{service_id}.{ext}"
        if p.exists():
            return FSInputFile(p)
    return None


def format_player_name(raw: str | None) -> str:
    """'Фамилия Отчество Имя' -> 'Фамилия Имя Отчество'."""
    if not raw:
        return ""
    parts = raw.split()
    if len(parts) == 3:
        surname, patronymic, name = parts
        return f"{surname} {name} {patronymic}"
    return raw


async def send_id_request(message: Message, state: FSMContext) -> None:
    """Отправляет фото/текст с запросом ID для текущего сервиса."""
    data = await state.get_data()
    service_id = data.get("service_id", 1)
    xid = database.get_user_xid(message.chat.id, service_id)
    caption = _id_caption(service_id)
    photo = _id_photo(service_id)
    kb = buttons.main_id_kb(xid) if xid else buttons.main_cancel_kb()
    if photo:
        await message.answer_photo(photo, caption=caption, reply_markup=kb)
    else:
        await message.answer(caption, reply_markup=kb)


async def send_id_error(message: Message, state: FSMContext, err: str, api_error: bool) -> None:
    """Ошибка ввода ID — тоже с фото сервиса (если есть), caption с текстом."""
    data = await state.get_data()
    service_id = data.get("service_id", 1)
    photo = _id_photo(service_id)
    kb = buttons.main_cancel_kb()
    caption = (
        f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> {html.quote(err)}.\n"
        + ("Попробуйте позже." if api_error else "Проверьте ID и введите снова.")
    )
    if photo:
        await message.answer_photo(photo, caption=caption, reply_markup=kb)
    else:
        await message.answer(caption, reply_markup=kb)


async def replenish_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    props = next((p for p in database.get_qr_props() if p[1] == callback.data), None)
    if not props:
        return
    await state.set_state(BotState.replenish_id)
    await state.update_data(replenish=props[1], props_id=props[0])
    await callback.message.edit_reply_markup(reply_markup=None)
    await send_id_request(callback.message, state)


def money(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def is_valid_xid(text: str) -> bool:
    return text.isdecimal() and 6 < len(text) <= 18


async def replenish_id_handler(message: Message, state: FSMContext) -> None:
    text = message.text or ""
    if not text.isdecimal():
        await message.answer("Укажите правильный ID (только цифры).")
        return
    if not is_valid_xid(text):
        await message.answer("Слишком короткий ID" if len(text) <= 6 else "Слишком длинный ID")
        return

    ok, player, err, api_error = await servcul.find_user_request(int(text))
    if not ok:
        await send_id_error(message, state, err, api_error)
        return

    await state.update_data(user_xbet_id=text)
    await state.set_state(BotState.replenish_sum)
    limits = database.get_limits()
    name = html.quote(format_player_name(player.get("Name") or player.get("name")))
    await message.answer(
        f"<tg-emoji emoji-id='5309762875705823313'>✅</tg-emoji> Игрок: {name}\n\n"
        "<tg-emoji emoji-id='5309795500277403547'>💰</tg-emoji> Введите сумму пополнения СОМ\n"
        f"<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji> Минимальная: {money(limits['min_replenish'])}\n"
        f"<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji> Максимальная: {money(limits['max_replenish'])}",
        reply_markup=buttons.main_sums_kb(),
    )


async def replenish_sum_handler(message: Message, state: FSMContext) -> None:
    text = message.text or ""
    if not text.isdecimal():
        await message.answer("Введите сумму пополнения!")
        return
    limits = database.get_limits()
    low, high = limits["min_replenish"], limits["max_replenish"]
    if not (len(text) <= 12 and low <= int(text) <= high):
        await message.answer(f"Минимальная: {money(low)}\nМаксимальная: {money(high)}")
        return

    data = await state.get_data()
    props = database.get_props_by_id(data.get("props_id"))
    if not props:
        await state.clear()
        await message.answer("Этот способ пополнения больше недоступен.",
                             reply_markup=buttons.main_kb(message.from_user.id))
        return

    await state.set_state(BotState.replenish_check)
    await state.update_data(amount=int(text))
    await message.answer("<tg-emoji emoji-id='5406745015365943482'>⬇️</tg-emoji>")
    requisites = await send_requisites(message, props, text)
    _timers[message.chat.id] = asyncio.create_task(timer(message, state, requisites))


async def send_requisites(message: Message, props, amount: str) -> Message:
    """Текстовые реквизиты или фото QR с кнопками-ссылками."""
    props_id, _, value, _ = props
    send_text = "<tg-emoji emoji-id='6037193420680729470'>📱</tg-emoji> Отправьте УКАЗАННУЮ СУММУ\nна счёт и ОТПРАВЬТЕ ЧЕК"
    photo = database.get_props_photo(props_id)
    if not photo:
        return await message.answer(
            f"Сумма к оплате: {html.code(amount)}\n\n"
            f"Реквизиты: {html.code(html.quote(value))}\nНажмите чтобы скопировать ☝\n\n{send_text}"
        )

    links = database.get_props_links(props_id)
    hint = "Отсканируйте QR или нажмите кнопку ниже" if links else "Отсканируйте QR"
    caption = f"Сумма к оплате: {html.code(amount)}\n\n{hint}\n\n{send_text}"
    try:
        return await message.answer_photo(photo, caption=caption, reply_markup=buttons.pay_links_kb(links))
    except TelegramBadRequest:
        logging.exception("Кнопки реквизита %s не приняты Telegram", props_id)
        return await message.answer_photo(photo, caption=caption)


async def timer(message: Message, state: FSMContext, requisites: Message, duration: int = 600):
    chat_id = message.chat.id
    me = asyncio.current_task()
    timer_message = await message.answer(WAIT_TEXT.format(*divmod(duration, 60)))
    loop = asyncio.get_running_loop()
    deadline = loop.time() + duration
    shown = duration

    while (remaining := round(deadline - loop.time())) > 0:
        await asyncio.sleep(1)
        if _timers.get(chat_id) is not me or await state.get_state() != BotState.replenish_check.state:
            for sent in (timer_message, requisites):
                try:
                    await sent.delete()
                except TelegramAPIError:
                    pass
            break
        if remaining != shown and (remaining % 5 == 0 or remaining <= 10):
            try:
                await timer_message.edit_text(WAIT_TEXT.format(*divmod(remaining, 60)))
                shown = remaining
            except TelegramBadRequest as e:
                logging.debug("Таймер: %s", e)
            except TelegramAPIError as e:
                logging.warning("Таймер: %s", e)
    else:
        if _timers.get(chat_id) is me and await state.get_state() == BotState.replenish_check.state:
            await state.clear()
            await message.answer(
                "<tg-emoji emoji-id='5312212278374861302'>🐬</tg-emoji> Время на оплату вышло. "
                "Если вы не отправили чек — операция отменена.",
                reply_markup=buttons.main_kb(message.from_user.id),
            )

    if _timers.get(chat_id) is me:
        del _timers[chat_id]


def user_label(message: Message) -> str:
    user = message.from_user
    return f"@{user.username}" if user.username else html.quote(user.first_name)


def new_request_id() -> int:
    return database.generate_unique_id(random.randint(100000, 999999))


def accepted_text(payment_id: int) -> str:
    return (
        f"<tg-emoji emoji-id='5258274739041883702'>🔍</tg-emoji> Заявка {payment_id} в рассмотрении...\n"
        "<tg-emoji emoji-id='5312161417372142817'>🍑</tg-emoji> Вы получите уведомление о зачислении средств\n\n"
        f"В случае неполадок → @{html.quote(constants.bot_admin)}"
    )


def _replenish_text(message: Message, service: str, xid: str, method: str, amount) -> str:
    return (
        f"Сервис: {html.bold(html.quote(service))}\nПользователь: {user_label(message)}\n"
        f"{html.quote(service)} ID: {html.code(xid)}\n"
        f"Метод: {html.quote(method)}\nСумма: {amount}"
    )


async def replenish_check_handler(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.set_state(BotState.waiting_response)
    xid, method, amount = data.get("user_xbet_id"), data.get("replenish"), data.get("amount")
    service = data.get("service", "MELBET")
    chat_id = message.chat.id
    payment_id = new_request_id()

    database.update_user(chat_id, message.from_user.username, xid, data.get("service_id", 1))
    database.update_payment_history(payment_id, chat_id, message.from_user.username, xid, amount, method, service)
    database.update_user_current_payment(chat_id, payment_id)

    text = _replenish_text(message, service, xid, method, amount)

    try:
        await message.bot.forward_message(constants.replenish_chat_id, chat_id, message.message_id)
        await message.bot.send_message(constants.replenish_chat_id, text)
        await message.bot.send_message(constants.replenish_chat_id, str(payment_id),
                                       reply_markup=buttons.main_inline_admin_replenish_kb())
    except TelegramAPIError:
        logging.exception("Заявка на пополнение %s не отправлена", payment_id)
        database.delete_payment(payment_id)
        await state.clear()
        await message.answer("Не удалось отправить заявку. Попробуйте ещё раз.",
                             reply_markup=buttons.main_kb(message.from_user.id))
        return

    # дубль во вторую группу — не критичен
    if getattr(constants, "second_chat_id", None):
        try:
            await message.bot.forward_message(constants.second_chat_id, chat_id, message.message_id)
            await message.bot.send_message(constants.second_chat_id, text)
            await message.bot.send_message(constants.second_chat_id, str(payment_id),
                                           reply_markup=buttons.main_inline_admin_replenish_kb())
        except TelegramAPIError:
            logging.warning("Не удалось продублировать заявку %s во вторую группу", payment_id)

    await message.answer(accepted_text(payment_id))


# ----------------------------------------------------------------------------------------------------


WITHDRAW_METHODS = {
    "withdraw1": ("QR (Любой банк)", "Отправьте <tg-emoji emoji-id='5309771942381785364'>🏪</tg-emoji> в виде фото (файлы не принимаются)"),
    "withdraw2": ("QR", "Отправьте свой QR"),
    "withdraw3": ("По номеру карты", "Введите номер кошелька"),
}


async def withdraw_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    if callback.data not in WITHDRAW_METHODS:
        return
    method, prompt = WITHDRAW_METHODS[callback.data]
    await state.set_state(BotState.withdraw_props)
    await state.update_data(withdraw=method)
    await callback.message.edit_text(f"Метод вывода: {method}")
    await callback.message.answer(prompt)


async def withdraw_props_handler(message: Message, state: FSMContext) -> None:
    if not message.photo:
        await message.answer("Пожалуйста загрузите фотографию", reply_markup=buttons.main_cancel_kb())
        return

    xid = database.get_user_data(message.chat.id)
    if not xid:
        await state.clear()
        await message.answer(
            "<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> Вывод доступен только тем пользователям, "
            "которые\nосуществляли пополнение через нашего бота",
            reply_markup=buttons.main_kb(message.from_user.id),
        )
        return

    await state.update_data(qr_file_id=message.photo[-1].file_id)
    await state.set_state(BotState.withdraw_id)
    await send_id_request(message, state)


async def withdraw_id_handler(message: Message, state: FSMContext) -> None:
    text = message.text or ""
    if not text.isdecimal():
        await message.answer("Укажите правильный ID (только цифры).")
        return
    if not is_valid_xid(text):
        await message.answer("Слишком короткий ID" if len(text) <= 6 else "Слишком длинный ID")
        return

    ok, player, err, api_error = await servcul.find_user_request(int(text))
    if not ok:
        await send_id_error(message, state, err, api_error)
        return

    await state.update_data(user_xbet_id=text)
    await state.set_state(BotState.withdraw_sum)
    low = database.get_limits()["min_withdraw"]
    name = html.quote(format_player_name(player.get("Name") or player.get("name")))
    await message.answer(
        f"<tg-emoji emoji-id='5309762875705823313'>✅</tg-emoji> Игрок: {name}\n\n"
        "<tg-emoji emoji-id='5309795500277403547'>💰</tg-emoji> Укажите сумму вывода СОМ.\n"
        f"<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji> Минимальная: {money(low)}",
        reply_markup=buttons.main_cancel_kb(),
    )


async def withdraw_sum_handler(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = message.text or ""
    low = database.get_limits()["min_withdraw"]
    if not (text.isdecimal() and len(text) <= 12 and int(text) >= low):
        await message.answer(f"Минимальная сумма вывода {money(low)} СОМ")
        return
    path = os.path.join("bot/images", "withdraw.png")
    if data["service_id"] == 2:
        path = os.path.join("bot/images", "withdraw1x.png")
    withdraw_photo = FSInputFile(path)

    await state.update_data(user_sum=int(text))
    await state.set_state(BotState.withdraw_code)
    await message.answer_photo(photo=withdraw_photo, caption=f"Введите код от {html.quote(data['service'])}\n\nАдрес: Манас > Jumpay:", reply_markup=buttons.main_cancel_kb())


async def withdraw_code_handler(message: Message, state: FSMContext) -> None:
    code = (message.text or "").strip()
    data = await state.get_data()
    service = data.get("service", "MELBET")
    if not 3 < len(code) <= 32:
        await message.answer(f"Введите код от {html.quote(service)}", reply_markup=buttons.main_cancel_kb())
        return

    await state.set_state(BotState.waiting_response)
    method, xid, amount = data.get("withdraw"), data.get("user_xbet_id"), data.get("user_sum")
    props = "QR"
    chat_id = message.chat.id
    payment_id = new_request_id()

    database.update_withdraw_history(payment_id, chat_id, message.from_user.username, xid, amount, code, method, props, service)
    database.update_user_current_payment(chat_id, payment_id)

    caption = (
        f"{html.bold('ЗАПРОС НА ВЫВОД')}\n\nСервис: {html.bold(html.quote(service))}\nПользователь: {user_label(message)}\n"
        f"Метод: {method}\nРеквизит: {html.code(props)}\n{html.quote(service)} ID: {html.code(xid)}\n"
        f"Код: {html.code(html.quote(code))}\nСумма: {amount}"
    )

    try:
        await message.bot.send_photo(
            chat_id=constants.withdraw_chat_id,
            photo=data.get("qr_file_id"),
            caption=caption,
        )
        await message.bot.send_message(constants.withdraw_chat_id, str(payment_id),
                                       reply_markup=buttons.main_inline_admin_withdraw_kb())
    except TelegramAPIError:
        logging.exception("Заявка на вывод %s не отправлена", payment_id)
        database.delete_withdraw(payment_id)
        await state.clear()
        await message.answer("Не удалось отправить заявку. Попробуйте ещё раз.",
                             reply_markup=buttons.main_kb(message.from_user.id))
        return

    # дубль во вторую группу — не критичен
    if getattr(constants, "second_chat_id", None):
        try:
            await message.bot.send_photo(
                chat_id=constants.second_chat_id,
                photo=data.get("qr_file_id"),
                caption=caption,
            )
            await message.bot.send_message(constants.second_chat_id, str(payment_id),
                                           reply_markup=buttons.main_inline_admin_withdraw_kb())
        except TelegramAPIError:
            logging.warning("Не удалось продублировать вывод %s во вторую группу", payment_id)

    await message.answer(accepted_text(payment_id))