import logging
import math


from aiogram import html
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, User

import constants
from bot.database import database
from bot.keyboards import buttons
from bot.services import servcul

class EditBot(StatesGroup):
    waiting_for_bot_status = State()
    waiting_for_admin = State()

    waiting_for_props_select = State()
    waiting_for_props = State()
    waiting_for_new_props = State()
    waiting_for_props_name = State()
    waiting_for_props_edit_or_delete = State()

    waiting_for_photo = State()

    waiting_for_contest_photo = State()
    waiting_for_contest_title = State()
    waiting_for_contest_description = State()

    waiting_for_access = State()
    waiting_for_access_give = State()
    waiting_for_access_delete = State()

    waiting_for_broadcast = State()
    waiting_for_broadcast_confirm = State()

    waiting_for_limit_select = State()
    waiting_for_limit_value = State()
    waiting_for_history_user = State()
    waiting_for_staff_action = State()
    waiting_for_staff_add = State()
    waiting_for_staff_remove = State()
    waiting_for_qr_name = State()
    waiting_for_qr_photo = State()
    waiting_for_qr_links = State()
    waiting_for_qr_edit = State()
    waiting_for_service_action = State()
    waiting_for_service_add = State()
    waiting_for_service_delete = State()
    waiting_for_service_instruction = State()
    waiting_for_service_instruction_text = State()


class BotState(StatesGroup):
    waiting_response = State()
    admin = State()
    replenish = State()
    replenish_id = State()
    replenish_sum = State()
    replenish_check = State()
    withdraw = State()
    contest = State()
    contest_participate = State()
    set_contest_winner = State()
    withdraw_props = State()
    withdraw_id = State()
    withdraw_sum = State()
    withdraw_code = State()
    insctruction = State()
    replenish_service = State()
    withdraw_service = State()


PENDING_TEXT = "У вас уже есть необработанная заявка. Дождитесь ответа системы!"


async def is_available(message: Message, state: FSMContext, user: User,
                       off_emoji: str = "5323772371830588991") -> bool:
    """Общая проверка: бот включён и нет необработанной заявки."""
    if database.get_bot_data()["status"] != "ACTIVE":
        text = f"<tg-emoji emoji-id='{off_emoji}'>🫡</tg-emoji> Бот временно не работает"
        if constants.is_staff(user.id):
            await message.answer(text, reply_markup=buttons.main_admin_kb(user.id))
            await state.set_state(BotState.admin)
        else:
            await message.answer(text)
        return False
    if database.has_pending_request(message.chat.id):
        await message.answer(PENDING_TEXT)
        return False
    return True


async def is_subscribed(bot, user_id) -> bool:
    member = await bot.get_chat_member(constants.channel, user_id)
    return member.status not in ("left", "kicked")


async def clear_state(message: Message, state: FSMContext) -> None:
    await state.clear()
    database.cancel_pending(message.chat.id)
    await message.answer("Очищено")


async def command_start_handler(message: Message, state: FSMContext, user: User | None = None) -> None:
    # Для inline-кнопок message.from_user - это сам бот, поэтому пользователь передаётся отдельно
    user = user or message.from_user
    database.add_subscriber(user.id, user.username)

    if not await is_available(message, state, user, off_emoji="5447445388183222331"):
        return
    if not await is_subscribed(message.bot, user.id):
        await message.answer("Чтобы продолжить, подпишитесь на канал", reply_markup=buttons.subscribe_kb())
        return

    await state.clear()
    await message.answer(
        f"<tg-emoji emoji-id='5199885118214255386'>👋</tg-emoji> Здравствуйте, {html.bold(html.quote(user.full_name))}!\n\n"
        "<tg-emoji emoji-id='5787537876686213037'>⚡</tg-emoji> Пополнение/Вывод: 0%\n"
        "<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Работаем 24/7\n"
        f"<tg-emoji emoji-id='5312365458383474419'>❓</tg-emoji> Служба поддержки: @{html.quote(constants.bot_admin)}",
        reply_markup=buttons.main_kb(user.id),
    )


async def start_bot_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    """Inline-кнопка "Запустить бота" из рассылки."""
    await callback.answer()
    await command_start_handler(callback.message, state, user=callback.from_user)


async def cancel_handler(message: Message, state: FSMContext):
    if database.has_pending_request(message.chat.id):
        await message.answer("<tg-emoji emoji-id='5258079378159453410'>✈️</tg-emoji> Пожалуйста дождитесь финального ответа системы!")
    else:
        await command_start_handler(message, state)


async def profile_handler(message: Message, state: FSMContext):
    user = message.from_user
    if not await is_available(message, state, user):
        return

    xids = database.get_user_xids(message.chat.id)
    payments = [p for p in database.get_user_payments(message.chat.id) if p[7] == "accepted"]
    withdraws = [w for w in database.get_user_withdraws(message.chat.id) if w[9] == "accepted"]
    points = database.get_user_points(message.chat.id) or 0
    if not xids or not (points or withdraws):
        await message.answer("Нет данных", reply_markup=buttons.main_kb(user.id))
        return

    replenish_sum = sum(p[5] for p in payments)
    withdraws_sum = sum(w[5] for w in withdraws)
    level = math.floor((points / 100) * replenish_sum / 100)
    member = await message.bot.get_chat_member(constants.channel, user.id)
    role = "<b>Админ</b>" if member.status in ("administrator", "creator") else "Пользователь"
    await message.answer(
        f"--------- {html.bold(html.quote(user.full_name))} ---------\n"
        f"<tg-emoji emoji-id='5309762875705823313'>✅</tg-emoji> Статус: {role}\n"
        f"<tg-emoji emoji-id='5312014881677934423'>➕</tg-emoji> Уровень: {level}\n\n"
        f"<tg-emoji emoji-id='5310191758255099001'>👛</tg-emoji> Пополнения: {points}\n"
        f"Сумма пополнений: {replenish_sum}\n\n"
        f"<tg-emoji emoji-id='5309771942381785364'>🏪</tg-emoji> Выводы: {len(withdraws)}\n"
        f"Сумма выводов: {withdraws_sum}",
        reply_markup=buttons.main_kb(user.id),
    )


async def replenish_handler(message: Message, state: FSMContext):
    if not await is_available(message, state, message.from_user):
        return
    if not database.get_props():
        await message.answer("Способы пополнения временно недоступны.")
        return
    await message.answer("<tg-emoji emoji-id='5406745015365943482'>⬇️</tg-emoji>", reply_markup=buttons.main_cancel_kb())
    await choose_service(message, state, BotState.replenish_service, ask_replenish_method)


async def withdraw_handler(message: Message, state: FSMContext):
    if not await is_available(message, state, message.from_user):
        return
    await message.answer("<tg-emoji emoji-id='5309771942381785364'>🏪</tg-emoji>", reply_markup=buttons.main_cancel_kb())
    await choose_service(message, state, BotState.withdraw_service, ask_withdraw_method)


async def choose_service(message: Message, state: FSMContext, select_state: State, next_step) -> None:
    """Если сервис один, окно выбора не показывается."""
    services = database.get_services()
    if len(services) > 1:
        await state.set_state(select_state)
        await message.answer("Выберите сервис:", reply_markup=buttons.services_kb(services))
        return
    service_id, name, _ = services[0]
    await state.update_data(service_id=service_id, service=name)
    await next_step(message, state)


async def ask_replenish_method(message: Message, state: FSMContext) -> None:
    await state.set_state(BotState.replenish)
    await message.answer("Выберите способ пополнения:",
                         reply_markup=buttons.main_inline_replenish_kb(database.get_props()))


async def ask_withdraw_method(message: Message, state: FSMContext) -> None:
    await state.set_state(BotState.withdraw)
    await message.answer("Выберите способ вывода:", reply_markup=buttons.main_inline_withdraw_kb())


async def service_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    current = await state.get_state()
    steps = {
        BotState.replenish_service.state: ask_replenish_method,
        BotState.withdraw_service.state: ask_withdraw_method,
    }
    if current not in steps:  # кнопка из старого сообщения
        await callback.answer("Эта кнопка уже не действует")
        return
    service = database.get_service(int(callback.data.split(":")[1]))
    if not service:
        await callback.answer("Сервис больше недоступен", show_alert=True)
        return
    await callback.answer()
    await state.update_data(service_id=service[0], service=service[1])
    await callback.message.edit_text(f"Сервис: {html.quote(service[1])}")
    await steps[current](callback.message, state)


async def check_subscruibe_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if await is_subscribed(callback.bot, callback.from_user.id):
        await callback.answer()
        await command_start_handler(callback.message, state, user=callback.from_user)
    else:
        await callback.answer("Вы не подписались!")


async def notify_user(callback: CallbackQuery, user_id: int, text: str) -> None:
    try:
        await callback.bot.send_message(user_id, text, reply_markup=buttons.main_kb(user_id))
    except TelegramAPIError:
        logging.warning("Не удалось уведомить пользователя %s", user_id)
        await callback.message.answer("⚠️ Пользователь не получил уведомление (возможно, заблокировал бота).")


async def finish_request(callback: CallbackQuery, result: str) -> None:
    await callback.answer()
    await callback.message.edit_text(result)  # клавиатура убирается вместе с текстом


ALREADY_DONE = "Заявка уже обработана или не найдена"


async def accept_replenish_query_handler(callback: CallbackQuery) -> None:
    payment_id = int(callback.message.text)
    payment = database.get_payment_by_id(payment_id)
    if not payment or payment[7] != "pending":
        await callback.answer(ALREADY_DONE, show_alert=True)
        return

    _, _, user_id, _, xid, amount, method, _, service = payment

    # Вызов API: пополнение счёта игрока
    ok, msg = await servcul.deposit_request(int(xid), amount)
    if not ok:
        await callback.answer(f"API: {msg}", show_alert=True)
        logging.warning("Deposit %s (xid=%s) не прошёл: %s", payment_id, xid, msg)
        return

    if not database.update_payment_status_by_id(payment_id):
        await callback.answer(ALREADY_DONE, show_alert=True)
        return

    database.update_user_points(user_id)
    await notify_user(callback, user_id,
        f'<tg-emoji emoji-id="5312326644764018054">✅</tg-emoji> Заявка №{payment_id} была успешно обработана.\n\n'
        f'<tg-emoji emoji-id="5310191758255099001">👛</tg-emoji> Сумма: {amount}\n'
        f'ID: {xid}\n'
        f'<tg-emoji emoji-id="5309762875705823313">✅</tg-emoji> Метод: {html.quote(method)}')
    await finish_request(callback, "Одобрен")

async def cancel_replenish_query_handler(callback: CallbackQuery) -> None:
    payment_id = int(callback.message.text)
    payment = database.get_payment_by_id(payment_id)
    if not payment or not database.delete_payment(payment_id):
        await callback.answer(ALREADY_DONE, show_alert=True)
        return

    await notify_user(callback, payment[2],
        f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> Заявка №{payment_id} была отклонена. "
        f"Проверьте {html.quote(payment[8])} ID или ЧЕК который вы отправили.\n\nСлужба поддержки: @{html.quote(constants.bot_admin)}")
    await finish_request(callback, "Отклонён")


async def accept_withdraw_query_handler(callback: CallbackQuery) -> None:
    payment_id = int(callback.message.text)
    payment = database.get_withdraw_by_id(payment_id)
    if not payment or not database.update_withdraw_status_by_id(payment_id):
        await callback.answer(ALREADY_DONE, show_alert=True)
        return

    _, _, user_id, _, xid, amount, code, method, props, _, service = payment
    await notify_user(callback, user_id,
        f'<tg-emoji emoji-id="5312326644764018054">✅</tg-emoji> Заявка №{payment_id} была успешно обработана.\n\n'
        f'<tg-emoji emoji-id="5310191758255099001">👛</tg-emoji> Сумма: {amount}\n'
        f'{'<tg-emoji emoji-id="5296459734197503138">✅</tg-emoji>' if html.quote(service) == 1 else "<tg-emoji emoji-id='5296381187835594597'>✅</tg-emoji>" if html.quote(service) == 2 else "<tg-emoji emoji-id='5257969358277222885'>🗝</tg-emoji>" if html.quote(service) == 3 else ""} ID: {xid}\n'
        f'<tg-emoji emoji-id="5309762875705823313">✅</tg-emoji> Метод: {html.quote(method)}\n'
        f'{'<tg-emoji emoji-id="5296459734197503138">✅</tg-emoji>' if html.quote(service) == 1 else "<tg-emoji emoji-id='5296381187835594597'>✅</tg-emoji>" if html.quote(service) == 2 else "<tg-emoji emoji-id='5257969358277222885'>🗝</tg-emoji>" if html.quote(service) == 3 else ""} Код: {html.quote(str(code))}\n'
        f'<tg-emoji emoji-id="5309771942381785364">🏪</tg-emoji> Реквизиты: {html.quote(props)}')
    await finish_request(callback, "Одобрен")


async def cancel_withdraw_query_handler(callback: CallbackQuery) -> None:
    payment_id = int(callback.message.text)
    payment = database.get_withdraw_by_id(payment_id)
    if not payment or not database.delete_withdraw(payment_id):
        await callback.answer(ALREADY_DONE, show_alert=True)
        return

    await notify_user(callback, payment[2],
        f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> Заявка №{payment_id} была отклонена. "
        f"Проверьте {html.quote(payment[10])} ID или НОМЕР который вы отправили.\n\nСлужба поддержки: @{html.quote(constants.bot_admin)}")
    await finish_request(callback, "Отклонён")


async def instruction_handler(message: Message, state: FSMContext):
    await message.answer("Инструкция", reply_markup=buttons.main_kb(message.from_user.id))


# ---------- Розыгрыши (отключены) ----------

# async def contest_handler(message: Message, state: FSMContext):
#     contest = database.get_active_contest()
#     if message.from_user.id == constants.owner: 
#      await state.set_state(BotState.admin)
#     else:
#      await state.set_state(BotState.contest)
     
#     if not contest:
#      await message.answer("В данный момент розыгрышей нет", reply_markup=buttons.main_contest_kb(message.from_user.id, contest, None))
#     else:
#      contest_id = contest[0]
#      title = contest[1]
#      description = contest[2]
#      winner = contest[3] or "Ещё не выбран"
#      path = os.path.join("bot/images", "contest.jpg")
#      photo = FSInputFile(path)
     
#      participants = database.get_current_contest_all_participants(contest_id)
#      participant = database.get_current_contest_participant(contest_id, message.chat.id)
#      markup = buttons.join_contest_kb() if message.from_user.id != constants.owner and not participant else None
     
#      await message.answer("🏆", reply_markup=buttons.main_contest_kb(message.from_user.id, contest, participants))
#      await message.answer_photo(photo, f"{title}\n\n{description}\n\nПобедитель: {winner}", reply_markup=markup)
#      if participant:
#          await message.answer(f"Вы участвуете ✅\n\nВаш ответ ({participant[3]})")
