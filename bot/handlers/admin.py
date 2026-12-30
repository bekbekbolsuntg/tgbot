import os
import re
from datetime import datetime
from pathlib import Path

from aiogram import html
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
import aiohttp
from bot.services import servcul
import constants
from bot.database import database
from bot.handlers.main import BotState, EditBot
from bot.keyboards.buttons import (
    access_kb,
    main_admin_kb,
    main_admin_props_edit_kb,
    main_admin_props_kb,
    main_cancel_kb,
    admins_kb,
    limits_kb,
    qr_done_kb,
    qr_edit_kb,
    services_admin_kb,
)

IMG_DIR = str(Path(__file__).resolve().parents[1] / "images")
os.makedirs(IMG_DIR, exist_ok=True)

ASK_ID = "Введите id пользователя telegram: \n\n<a href='tg-user.id'>Узнать id</a>"
MESSAGE_LIMIT = 4000


async def send_long(message: Message, title: str, blocks: list[str]) -> None:
    """Склеивает записи в крупные сообщения, чтобы не ловить flood-limit."""
    chunk = title
    for block in blocks:
        if len(chunk) + len(block) + 2 > MESSAGE_LIMIT:
            await message.answer(chunk)
            chunk = block
        else:
            chunk += "\n\n" + block
    await message.answer(chunk)


async def access_handler(message: Message, state: FSMContext):
    if message.text == "Дать доступ":
        await state.set_state(EditBot.waiting_for_access_give)
        await message.answer(ASK_ID, reply_markup=main_cancel_kb())
    elif message.text == "Убрать доступ":
        await state.set_state(EditBot.waiting_for_access_delete)
        await message.answer(ASK_ID, reply_markup=main_cancel_kb())


def parse_id(text: str | None) -> int | None:
    return int(text) if text and text.isdecimal() and 0 < len(text) <= 18 and int(text) > 0 else None


async def give_access(message: Message, state: FSMContext):
    user_id = parse_id(message.text)
    if not user_id:
        await message.answer(ASK_ID, reply_markup=main_cancel_kb())
    elif database.get_access_by_id(user_id):
        await message.answer("Ошибка, данный пользователь уже добавлен", reply_markup=access_kb())
        await state.set_state(EditBot.waiting_for_access)
    else:
        database.give_access(user_id)
        await message.answer("Доступ выдан", reply_markup=main_admin_kb(message.from_user.id))
        await state.set_state(BotState.admin)


async def delete_access(message: Message, state: FSMContext):
    user_id = parse_id(message.text)
    if not user_id:
        await message.answer(ASK_ID, reply_markup=main_cancel_kb())
    elif not database.delete_access(user_id):
        await message.answer("Ошибка, такого пользователя нет в списке", reply_markup=access_kb())
        await state.set_state(EditBot.waiting_for_access)
    else:
        await message.answer("Доступ убран", reply_markup=main_admin_kb(message.from_user.id))
        await state.set_state(BotState.admin)


async def send_info(message: Message):
    if not constants.is_owner(message.from_user.id):
        await message.answer("Панель администратора", reply_markup=main_admin_kb(message.from_user.id))
        return
    admin = html.quote(database.get_bot_data()["admin"] or "none")
    lines = [f"{html.quote(col[1])} {html.quote(col[2])}" for col in database.get_props()]
    await message.answer(f"Поддержка: @{admin}")
    await message.answer("\n".join(["Реквизиты: ", *lines]), reply_markup=main_admin_kb(message.from_user.id))


async def handle_admin(message: Message, state: FSMContext):
    new_admin = (message.text or "").strip().lstrip("@")
    if re.fullmatch(r"[A-Za-z0-9_]{3,32}", new_admin):
        database.update_admin(new_admin)
        constants.bot_admin = new_admin
        await message.answer(f"Служба поддержки обновлена и сохранена. Новый admin: {new_admin}", reply_markup=main_admin_kb(message.from_user.id))
        await state.set_state(BotState.admin)
    else:
        await message.answer("Произошла ошибка при обновлении данных. Попробуйте снова.", reply_markup=main_cancel_kb())


async def handle_props_select(message: Message, state: FSMContext):
    for props_id, name, props, _ in database.get_props():
        if f"{name} {props}" == message.text:
            await state.update_data(props_id=props_id)
            if database.get_props_photo(props_id):
                await state.set_state(EditBot.waiting_for_qr_edit)
                await message.answer("QR-реквизит. Что изменить?", reply_markup=qr_edit_kb())
                return
            await state.set_state(EditBot.waiting_for_new_props)
            await message.answer("Введите новое значение, имя:", reply_markup=main_admin_props_edit_kb())
            return


async def handle_props_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    # имя уходит в callback_data кнопки, а там лимит 64 байта
    if not name or len(name.encode()) > 64:
        await message.answer("Введите имя текстом (покороче):", reply_markup=main_cancel_kb())
        return
    if database.props_name_exists(name):
        await message.answer("Реквизит с таким именем уже есть, введите другое:", reply_markup=main_cancel_kb())
        return
    await state.update_data(name=name)
    await state.set_state(EditBot.waiting_for_props)
    await message.answer("Номер, номер счета и т.п:", reply_markup=main_cancel_kb())


async def handle_props(message: Message, state: FSMContext):
    props = message.text
    name = (await state.get_data()).get("name")
    if not props or not name:
        await message.answer("Произошла ошибка при обновлении данных. Попробуйте снова.", reply_markup=main_cancel_kb())
        return
    database.add_props(name, props)
    await state.set_state(BotState.admin)
    await message.answer(f"Реквизит обновлен и сохранен. Новый реквизит: {html.quote(name)} {html.quote(props)}",
                         reply_markup=main_admin_kb(message.from_user.id))


async def handle_new_props(message: Message, state: FSMContext):
    if message.text == "Удалить":
        props_id = (await state.get_data()).get("props_id")
        if props_id is None:
            await message.answer("❌ Ошибка: ID реквизита не найден.")
            return
        database.delete_props(props_id)
        await message.answer("✅ Реквизит успешно удалён.", reply_markup=main_admin_kb(message.from_user.id))
        await state.set_state(BotState.admin)
        return

    name = (message.text or "").strip()
    if not name or len(name.encode()) > 64:
        await message.answer("Введите имя текстом (покороче):")
        return
    if database.props_name_exists(name, (await state.get_data()).get("props_id")):
        await message.answer("Реквизит с таким именем уже есть, введите другое:")
        return
    await state.update_data(name=name)
    await state.set_state(EditBot.waiting_for_props_edit_or_delete)
    await message.answer("Введите новый реквизит: ")


async def handle_props_edit_or_delete(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Введите новый реквизит: ")
        return
    data = await state.get_data()
    database.update_props(data.get("name"), data.get("props_id"), message.text)
    await message.answer(f"Реквизит обновлен и сохранен. Новый реквизит: {html.quote(message.text)}",
                         reply_markup=main_admin_kb(message.from_user.id))
    await state.set_state(BotState.admin)


async def handle_photo(message: Message, state: FSMContext):
    try:
        await message.bot.download(message.photo[-1], destination=os.path.join(IMG_DIR, "qr.jpg"))
    except Exception:
        await message.answer("Ошибка при чтении QR. Убедитесь что в изображении нет никаких помех")
        return
    await message.answer("Изображение обновлено и сохранено.", reply_markup=main_admin_kb(message.from_user.id))
    await state.set_state(BotState.admin)


async def admin_handler(message: Message, state: FSMContext) -> None:
    await send_info(message)
    await state.set_state(BotState.admin)


STATUSES = {"pending": "⏳ Ожидает", "accepted": "✅ Одобрена",
            "rejected": "❌ Отклонена", "cancelled": "🚫 Отменена"}
USER_HISTORY_LIMIT = 30


def by_date(rows):
    # id заявок случайные, поэтому сортируем по дате
    return sorted(rows, key=lambda r: datetime.strptime(r[1], "%d.%m.%Y-%H:%M"))


def format_payment(row) -> str:
    pid, date, user_id, username, xid, amount, method, status, service = row
    return (f"Пополнение № {pid}\n{date}\nСтатус: {STATUSES.get(status, status)}\n\n"
            f"ID: {user_id}\nПользователь: @{username}\n{html.quote(service)} ID: {xid}\n"
            f"Сумма: {amount}\nМетод: {html.quote(str(method))}")


def format_withdraw(row, show_code: bool) -> str:
    wid, date, user_id, username, xid, amount, code, method, props, status, service = row
    text = (f"Вывод № {wid}\n{date}\nСтатус: {STATUSES.get(status, status)}\n\n"
            f"ID: {user_id}\nПользователь: @{username}\n{html.quote(service)} ID: {xid}\n"
            f"Сумма: {amount}\nМетод: {html.quote(str(method))}\nРеквизит: {html.quote(str(props))}")
    # Код вывода - это фактически деньги, его видят только владельцы
    return text + f"\nКод: {html.quote(str(code))}" if show_code else text


async def show_requests(message: Message, payments, withdraws, titles=("Пополнения", "Выводы")) -> None:
    show_code = constants.is_owner(message.from_user.id)
    await send_long(message, f"--------{titles[0]}----------", [format_payment(p) for p in by_date(payments)])
    await send_long(message, f"--------{titles[1]}----------",
                    [format_withdraw(w, show_code) for w in by_date(withdraws)])


async def show_history(message: Message) -> None:
    await show_requests(message, database.get_all_payments(), database.get_all_withdraws())


async def show_pending(message: Message) -> None:
    await show_requests(message,
                        [p for p in database.get_all_payments() if p[7] == "pending"],
                        [w for w in database.get_all_withdraws() if w[9] == "pending"],
                        ("Ожидают пополнения", "Ожидают выводы"))


async def handle_history_user(message: Message, state: FSMContext) -> None:
    query = (message.text or "").strip()
    valid = re.fullmatch(r"\d{1,18}|@?[A-Za-z0-9_]{3,32}", query)
    ids = database.find_user_ids(query) if valid else []
    if not ids:
        await message.answer("Пользователь не найден. Введите Telegram ID, @username или ID в сервисе:",
                             reply_markup=main_cancel_kb())
        return

    for user_id in ids[:5]:
        payments = database.get_user_payments(user_id)
        withdraws = database.get_user_withdraws(user_id)
        paid = sum(p[5] for p in payments if p[7] == "accepted")
        withdrawn = sum(w[5] for w in withdraws if w[9] == "accepted")
        ids_text = "".join(f"{html.quote(n)} ID: {x}\n" for n, x in database.get_user_xids(user_id))
        await message.answer(
            f"👤 <a href='tg://user?id={user_id}'>Пользователь {user_id}</a>\n"
            f"{ids_text}"
            f"Заявок на пополнение: {len(payments)}, одобрено на {paid} СОМ\n"
            f"Заявок на вывод: {len(withdraws)}, одобрено на {withdrawn} СОМ\n"
            f"Ниже последние {USER_HISTORY_LIMIT} каждого вида."
        )
        await show_requests(message, by_date(payments)[-USER_HISTORY_LIMIT:],
                            by_date(withdraws)[-USER_HISTORY_LIMIT:])
    await state.set_state(BotState.admin)
    await message.answer("Готово", reply_markup=main_admin_kb(message.from_user.id))


async def show_stats(message: Message) -> None:
    s = database.get_stats()
    count, total, today = s["payments"]
    w_count, w_total, w_today = s["withdraws"]
    await message.answer(
        "📊 <b>Статистика</b>\n\n"
        f"Пользователей: {s['users']} (заблокировали бота: {s['blocked']})\n\n"
        f"<b>Пополнения</b>: {count} на {total} СОМ\nСегодня: {today} СОМ\nОжидают: {s['payments_pending']}\n\n"
        f"<b>Выводы</b>: {w_count} на {w_total} СОМ\nСегодня: {w_today} СОМ\nОжидают: {s['withdraws_pending']}",
        reply_markup=main_admin_kb(message.from_user.id),
    )


# Доступно назначенным админам; всё остальное - только владельцам
STAFF_ACTIONS = {"📢 Рассылка", "📊 Статистика", "История", "👤 История пользователя", "⏳ Ожидающие заявки"}


async def admin_ops(message: Message, state: FSMContext) -> None:
    if message.text not in STAFF_ACTIONS and not constants.is_owner(message.from_user.id):
        await message.answer("Недостаточно прав", reply_markup=main_admin_kb(message.from_user.id))
        return
    match message.text:
        case "👤 История пользователя":
            await state.set_state(EditBot.waiting_for_history_user)
            await message.answer("Введите Telegram ID, @username или ID в сервисе:", reply_markup=main_cancel_kb())
        case "⏳ Ожидающие заявки":
            await show_pending(message)
        case "💰 Лимиты":
            await state.set_state(EditBot.waiting_for_limit_select)
            limits = database.get_limits()
            await message.answer(
                f"Мин. пополнение: {limits['min_replenish']}\nМакс. пополнение: {limits['max_replenish']}\n"
                f"Мин. вывод: {limits['min_withdraw']}\n\nЧто изменить?", reply_markup=limits_kb())
        case "👥 Админы":
            await state.set_state(EditBot.waiting_for_staff_action)
            lines = [f"<a href='tg://user?id={i}'>{i}</a>" + (f" @{u}" if u else "") for i, u in database.get_admins()]
            await send_long(message, "Админы:", lines or ["пока нет"])
            await message.answer("Выберите действие:", reply_markup=admins_kb())
        case "🎮 Сервисы":
            await state.set_state(EditBot.waiting_for_service_action)
            names = "\n".join(html.quote(name) for _, name, _ in database.get_services())
            await message.answer(f"Сервисы:\n{names}", reply_markup=services_admin_kb())
        case "📷 Добавить QR":
            await state.set_state(EditBot.waiting_for_qr_name)
            await message.answer("Введите название способа (например, название банка):", reply_markup=main_cancel_kb())
        case "Редактировать службу поддержки":
            await state.set_state(EditBot.waiting_for_admin)
            await message.answer("Введите имя пользователя (@ вводить не нужно!):", reply_markup=main_cancel_kb())
        case "Редактировать реквизиты":
            await state.set_state(EditBot.waiting_for_props_select)
            await message.answer("Выберите реквизит:", reply_markup=main_admin_props_kb(database.get_props()))
        case "Загрузить другой QR":
            await state.set_state(EditBot.waiting_for_photo)
            await message.answer("Отправьте фото:", reply_markup=main_cancel_kb())
        case "Добавить реквизит":
            await state.set_state(EditBot.waiting_for_props_name)
            await message.answer("Введите имя (Банк и т.п):", reply_markup=main_cancel_kb())
        case "📢 Рассылка":
            await state.set_state(EditBot.waiting_for_broadcast)
            await message.answer("Отправьте сообщение для рассылки (текст, фото, видео, файл):",
                                 reply_markup=main_cancel_kb())
        case "📊 Статистика":
            await show_stats(message)
        case "🏦 Баланс кассы":
          async with aiohttp.ClientSession() as s:
            try:
                r = await servcul.balance(s)
                text = f"💰 Баланс кассы: {r.get('Balance')}\n📊 Лимит: {r.get('Limit')}"
            except servcul.ServculError as e:
                text = f"⚠️ Не удалось получить баланс: {e}"
            await message.answer(text, reply_markup=main_admin_kb(message.from_user.id))
        case "История":
            await show_history(message)
        case "Откл/Вкл бота":
            turn_on = database.get_bot_data()["status"] != "ACTIVE"
            database.update_bot_status("ACTIVE" if turn_on else "OFF")
            await message.answer("Бот включен" if turn_on else "Бот отключен", reply_markup=main_admin_kb(message.from_user.id))
        case "Разрешения":
            users = [f"tg://user?id={col[0]}" for col in database.get_access()]
            await send_long(message, "Список разрешений: ", users)
            await state.set_state(EditBot.waiting_for_access)
            await message.answer("Выберите действие:", reply_markup=access_kb())


# ---------- Розыгрыши (отключены: нужные функции базы данных закомментированы) ----------

# async def handle_photo_for_contest(message: Message, state: FSMContext):
#     photo = message.photo[-1]
#     file = await message.bot.get_file(photo.file_id)
#
#     new_path = os.path.join(IMG_DIR, f"contest.jpg ")
#     try:
#      await state.set_state(EditBot.waiting_for_contest_title)
#      await message.bot.download_file(file.file_path, destination=new_path)
#      await message.answer("Введите заголовок:", reply_markup=main_cancel_kb())
#     except Exception:
#      await message.answer("Ошибка при загрузке изображения. Попробуйте отправить другое")
#
# async def handle_title_for_contest(message: Message, state: FSMContext):
#     await state.update_data(title=message.text)   
#     await state.set_state(EditBot.waiting_for_contest_description)
#     await message.answer("Введите описание:")
#
# async def handle_description_for_contest(message: Message, state: FSMContext):
#     data = await state.get_data()   
#     title = data["title"]
#     description = message.text
#     path = os.path.join(IMG_DIR, "contest.jpg")
#     if os.path.exists(path):
#         photo = FSInputFile(path)   
#         await message.answer_photo(photo, reply_markup=main_kb(message.from_user.id))
#     await message.answer(f"{title}\n\n{description}")
#     database.create_contest(title, description)
#
# async def handle_contest_winner(message: Message, state: FSMContext):
#     try:
#      contest = database.get_active_contest()
#      contest_id = contest[0]
#      title = contest[1]
#      description = contest[2]
#      winner = database.get_current_contest_participant(contest_id, message.text)
#      database.update_contest_winner(contest_id, message.text)
#
#      await message.answer(f"Победитель: {winner[0]} {winner[1]} ({winner[3]})", reply_markup=main_kb(message.from_user.id))
#      await message.bot.send_message(winner[0], "Поздравляем вы победили в розыгрыше! 🎉 \n\nСвяжитесь с администратором для получения приза или дождитесь самого администратора!")
#      path = os.path.join("bot/images", "contest.jpg")
#      photo = FSInputFile(path)
#      winner_username = winner[1] if not winner[1] == "@None" else winner[2]
#      await message.bot.send_photo(chat_id=constants.channel, photo=photo, caption=f"{title}\n\n{description}\n\nПобедитель: {winner_username} ({winner[3]})")
#      state.clear()
#     except Exception as _ex:
#      await message.answer("Ошибка :(")
