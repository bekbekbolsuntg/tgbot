"""Разделы только для владельцев: лимиты, админы, QR-реквизиты, сервисы."""
from aiogram import html
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import constants
from bot.database import database
from bot.handlers.main import BotState, EditBot
from bot.keyboards import buttons

LIMITS = {"Мин. пополнение": "min_replenish", "Макс. пополнение": "max_replenish", "Мин. вывод": "min_withdraw"}
MAX_LIMIT = 1_000_000_000
MAX_LINKS = 8
LINKS_HELP = (
    "Отправьте кнопки, каждая с новой строки:\n"
    "<code>Название | https://ссылка</code>\n\n"
    "Можно несколько. Чтобы оставить QR без кнопок, нажмите «✅ Готово»."
)


async def back_to_panel(message: Message, state: FSMContext, text: str) -> None:
    await state.set_state(BotState.admin)
    await message.answer(text, reply_markup=buttons.main_admin_kb(message.from_user.id))


# ---------- Лимиты ----------

async def handle_limit_select(message: Message, state: FSMContext) -> None:
    if message.text not in LIMITS:
        await message.answer("Выберите лимит кнопкой.", reply_markup=buttons.limits_kb())
        return
    await state.update_data(limit=LIMITS[message.text])
    await state.set_state(EditBot.waiting_for_limit_value)
    await message.answer("Введите новое значение в СОМ:", reply_markup=buttons.main_cancel_kb())


async def handle_limit_value(message: Message, state: FSMContext) -> None:
    text = (message.text or "").replace(" ", "")
    if not (text.isdecimal() and len(text) <= 10 and 0 < int(text) <= MAX_LIMIT):
        await message.answer("Введите целое число больше нуля:")
        return

    key = (await state.get_data())["limit"]
    limits = database.get_limits() | {key: int(text)}
    if limits["min_replenish"] > limits["max_replenish"]:
        await message.answer("Минимум пополнения не может быть больше максимума. Введите другое значение:")
        return
    database.update_limit(key, int(text))
    await back_to_panel(message, state, "Лимит сохранён.")


# ---------- Админы ----------

async def handle_staff_action(message: Message, state: FSMContext) -> None:
    if message.text == "Назначить админа":
        await state.set_state(EditBot.waiting_for_staff_add)
    elif message.text == "Снять админа":
        await state.set_state(EditBot.waiting_for_staff_remove)
    else:
        await message.answer("Выберите действие кнопкой.", reply_markup=buttons.admins_kb())
        return
    await message.answer("Введите Telegram ID пользователя:", reply_markup=buttons.main_cancel_kb())


def parse_user_id(text: str | None) -> int | None:
    return int(text) if text and text.isdecimal() and len(text) <= 18 and int(text) > 0 else None


async def handle_staff_add(message: Message, state: FSMContext) -> None:
    user_id = parse_user_id(message.text)
    if not user_id:
        await message.answer("Нужен числовой ID:")
        return
    if constants.is_owner(user_id):
        await back_to_panel(message, state, "Это владелец, у него уже полный доступ.")
        return
    if not database.add_admin(user_id):
        await back_to_panel(message, state, "Этот пользователь уже админ.")
        return
    try:
        await message.bot.send_message(user_id, "Вам выданы права админа.", reply_markup=buttons.main_kb(user_id))
        result = "Админ назначен."
    except TelegramAPIError:
        result = "Админ назначен. Уведомить не удалось: пусть отправит боту /start."
    await back_to_panel(message, state, result)


async def handle_staff_remove(message: Message, state: FSMContext) -> None:
    user_id = parse_user_id(message.text)
    if not user_id:
        await message.answer("Нужен числовой ID:")
        return
    if not database.remove_admin(user_id):
        await back_to_panel(message, state, "Такого админа нет.")
        return
    try:
        await message.bot.send_message(user_id, "Права админа сняты.", reply_markup=buttons.main_kb(user_id))
    except TelegramAPIError:
        pass
    await back_to_panel(message, state, "Админ снят.")


# ---------- QR-реквизиты ----------

def parse_links(text: str) -> list[tuple[str, str]]:
    """Строки вида "Название | ссылка". ValueError с номером строки при ошибке."""
    links = []
    for number, line in enumerate(filter(None, map(str.strip, text.splitlines())), 1):
        title, separator, url = line.partition("|")
        if not separator:
            title, url = "Оплатить", line
        title, url = title.strip() or "Оплатить", url.strip()
        if not url.startswith(("https://", "http://", "tg://")) or any(c.isspace() for c in url):
            raise ValueError(f"Строка {number}: ссылка должна начинаться с https:// и не содержать пробелов.")
        links.append((title[:64], url))
    if not links or len(links) > MAX_LINKS:
        raise ValueError(f"Отправьте от 1 до {MAX_LINKS} кнопок.")
    return links


async def handle_qr_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name or len(name.encode()) > 64 or database.props_name_exists(name):
        await message.answer("Введите другое название (короткое и не занятое):")
        return
    await state.update_data(name=name, props_id=None)
    await state.set_state(EditBot.waiting_for_qr_photo)
    await message.answer("Отправьте фото QR-кода:", reply_markup=buttons.main_cancel_kb())


async def handle_qr_photo(message: Message, state: FSMContext) -> None:
    if not message.photo:
        await message.answer("Отправьте QR именно как фото, не файлом.")
        return
    photo = message.photo[-1].file_id
    props_id = (await state.get_data()).get("props_id")
    if props_id:  # замена фото у существующего реквизита
        database.update_props_photo(props_id, photo)
        await back_to_panel(message, state, "Фото QR обновлено.")
        return
    await state.update_data(photo=photo)
    await state.set_state(EditBot.waiting_for_qr_links)
    await message.answer(LINKS_HELP, reply_markup=buttons.qr_done_kb())


async def handle_qr_links(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    if message.text == "✅ Готово":
        links = []
    else:
        try:
            links = parse_links(message.text or "")
            # Пробная отправка: Telegram сам проверит ссылки, заодно это предпросмотр
            await message.answer("Так будут выглядеть кнопки:", reply_markup=buttons.pay_links_kb(links))
        except ValueError as e:
            await message.answer(str(e))
            return
        except TelegramAPIError:
            await message.answer("Telegram не принял одну из ссылок. Проверьте и отправьте ещё раз.")
            return

    if data.get("props_id"):
        database.set_props_links(data["props_id"], links)
        result = "Кнопки обновлены."
    else:
        database.add_qr_props(data["name"], data["photo"], links)
        result = f"QR-реквизит «{html.quote(data['name'])}» добавлен."
    await back_to_panel(message, state, result)


async def handle_qr_edit(message: Message, state: FSMContext) -> None:
    if message.text == "Заменить фото":
        await state.set_state(EditBot.waiting_for_qr_photo)
        await message.answer("Отправьте новое фото QR-кода:", reply_markup=buttons.main_cancel_kb())
    elif message.text == "Изменить кнопки":
        await state.set_state(EditBot.waiting_for_qr_links)
        await message.answer(LINKS_HELP, reply_markup=buttons.qr_done_kb())
    elif message.text == "Удалить":
        database.delete_props((await state.get_data())["props_id"])
        await back_to_panel(message, state, "✅ Реквизит успешно удалён.")
    else:
        await message.answer("Выберите действие кнопкой.", reply_markup=buttons.qr_edit_kb())


# ---------- Сервисы ----------

def find_service(name: str | None):
    return next((s for s in database.get_services() if s[1] == name), None)


async def handle_service_action(message: Message, state: FSMContext) -> None:
    if message.text == "Добавить сервис":
        await state.set_state(EditBot.waiting_for_service_add)
        await message.answer("Введите название сервиса:", reply_markup=buttons.main_cancel_kb())
        return
    steps = {
        "Удалить сервис": (EditBot.waiting_for_service_delete, "Какой сервис удалить?"),
        "Инструкция вывода": (EditBot.waiting_for_service_instruction, "Для какого сервиса?"),
    }
    if message.text not in steps:
        await message.answer("Выберите действие кнопкой.", reply_markup=buttons.services_admin_kb())
        return
    next_state, question = steps[message.text]
    await state.set_state(next_state)
    await message.answer(question, reply_markup=buttons.services_choice_kb(database.get_services()))


async def handle_service_add(message: Message, state: FSMContext) -> None:
    name = " ".join((message.text or "").split())
    if not 2 <= len(name) <= 32:
        await message.answer("Название должно быть от 2 до 32 символов:")
        return
    if not database.add_service(name):
        await message.answer("Такой сервис уже есть, введите другое название:")
        return
    await back_to_panel(message, state, f"Сервис {html.quote(name)} добавлен.")


async def handle_service_delete(message: Message, state: FSMContext) -> None:
    service = find_service(message.text)
    if not service:
        await message.answer("Выберите сервис кнопкой.")
    elif database.delete_service(service[0]):
        await back_to_panel(message, state, "Сервис удалён. Его заявки остались в истории.")
    else:
        await back_to_panel(message, state, "Нельзя удалить единственный сервис.")


async def handle_service_instruction(message: Message, state: FSMContext) -> None:
    service = find_service(message.text)
    if not service:
        await message.answer("Выберите сервис кнопкой.")
        return
    await state.update_data(edit_service_id=service[0])
    await state.set_state(EditBot.waiting_for_service_instruction_text)
    await message.answer("Отправьте текст инструкции: как получить код вывода.", reply_markup=buttons.main_cancel_kb())


async def handle_service_instruction_text(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Отправьте инструкцию текстом:")
        return
    # html_text сохраняет форматирование и эмодзи
    database.update_service_instruction((await state.get_data())["edit_service_id"], message.html_text)
    await back_to_panel(message, state, "Инструкция сохранена.")
