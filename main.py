import asyncio
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.storage.memory import MemoryStorage

import constants
import bot.handlers.admin as admin_handlers
import bot.handlers.broadcast as broadcast_handlers
import bot.handlers.main as main_handlers
import bot.handlers.user as user_handlers
from bot.handlers.main import BotState, EditBot

dp = Dispatcher(storage=MemoryStorage())

is_owner = F.from_user.id.in_(constants.owners)
is_staff_chat = F.message.chat.id.in_({constants.replenish_chat_id, constants.withdraw_chat_id})


def register_handlers() -> None:
    # Порядок важен: срабатывает первый подходящий обработчик
    msg = dp.message.register
    callback = dp.callback_query.register
    # Бот отвечает на сообщения только в личных чатах
    dp.message.filter(F.chat.type == "private")

    # Команды и кнопки меню
    msg(main_handlers.command_start_handler, CommandStart())
    msg(main_handlers.clear_state, F.text == "clearbotstate404", is_owner)
    msg(main_handlers.cancel_handler, F.text == "Отменить")
    msg(main_handlers.profile_handler, F.text == "👤 Личный кабинет")
    msg(main_handlers.replenish_handler, F.text == "Пополнение")
    msg(main_handlers.withdraw_handler, F.text == "Вывод")
    msg(main_handlers.instruction_handler, F.text == "Инструкция")

    # ADMIN (только для владельцев)
    msg(admin_handlers.admin_handler, F.text == "⚙️ Настройки", is_owner)
    for handler, *filters in (
        (admin_handlers.admin_ops, BotState.admin),
        (admin_handlers.handle_admin, EditBot.waiting_for_admin),
        (admin_handlers.handle_props_select, EditBot.waiting_for_props_select),
        (admin_handlers.handle_props, EditBot.waiting_for_props),
        (admin_handlers.handle_new_props, EditBot.waiting_for_new_props),
        (admin_handlers.handle_props_name, EditBot.waiting_for_props_name),
        (admin_handlers.handle_props_edit_or_delete, EditBot.waiting_for_props_edit_or_delete),
        (admin_handlers.handle_photo, EditBot.waiting_for_photo, F.photo),
        (admin_handlers.access_handler, EditBot.waiting_for_access),
        (admin_handlers.give_access, EditBot.waiting_for_access_give),
        (admin_handlers.delete_access, EditBot.waiting_for_access_delete),
        (broadcast_handlers.handle_broadcast, EditBot.waiting_for_broadcast),
        (broadcast_handlers.handle_broadcast_confirm, EditBot.waiting_for_broadcast_confirm),
    ):
        msg(handler, *filters, is_owner)

    # USER WITHDRAW
    msg(user_handlers.withdraw_props_handler, BotState.withdraw_props)
    msg(user_handlers.withdraw_id_handler, BotState.withdraw_id)
    msg(user_handlers.withdraw_sum_handler, BotState.withdraw_sum)
    msg(user_handlers.withdraw_code_handler, BotState.withdraw_code)

    # USER REPLENISH
    msg(user_handlers.replenish_id_handler, BotState.replenish_id)
    msg(user_handlers.replenish_sum_handler, BotState.replenish_sum)
    msg(user_handlers.replenish_check_handler, BotState.replenish_check, F.photo)

    # Кнопки с фиксированными данными регистрируются раньше кнопок по состояниям
    callback(main_handlers.start_bot_query_handler, F.data == "start_bot")
    callback(main_handlers.check_subscruibe_query_handler, F.data == "subscribe")
    callback(main_handlers.accept_replenish_query_handler, F.data == "accept", is_staff_chat)
    callback(main_handlers.cancel_replenish_query_handler, F.data == "cancel", is_staff_chat)
    callback(main_handlers.accept_withdraw_query_handler, F.data == "waccept", is_staff_chat)
    callback(main_handlers.cancel_withdraw_query_handler, F.data == "wcancel", is_staff_chat)
    callback(user_handlers.replenish_query_handler, BotState.replenish)
    callback(user_handlers.withdraw_query_handler, BotState.withdraw)


async def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    token = os.getenv("TOKEN")
    if not token:
        sys.exit("Не найден TOKEN в файле .env")

    register_handlers()
    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
