import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.database import database
from bot.handlers.main import BotState, EditBot
from bot.keyboards import buttons

_task: asyncio.Task | None = None


async def handle_broadcast(message: Message, state: FSMContext) -> None:
    """Получает сообщение и показывает, как его увидят пользователи."""
    if message.media_group_id:
        await message.answer("Альбомы не поддерживаются, отправьте одно фото или видео.")
        return
    try:
        await message.copy_to(message.chat.id, reply_markup=buttons.broadcast_kb())
    except TelegramAPIError:
        await message.answer("Такое сообщение разослать нельзя, отправьте другое.")
        return

    await state.update_data(broadcast_message_id=message.message_id)
    await state.set_state(EditBot.waiting_for_broadcast_confirm)
    await message.answer(
        f"Выше предпросмотр. Получателей: {len(database.get_subscribers())}. Отправить?",
        reply_markup=buttons.broadcast_confirm_kb(),
    )


async def handle_broadcast_confirm(message: Message, state: FSMContext) -> None:
    global _task
    if message.text != "✅ Отправить":
        await message.answer("Нажмите «✅ Отправить» или «Отменить».")
        return
    if _task and not _task.done():
        await message.answer("Предыдущая рассылка ещё идёт, подождите отчёт.")
        return

    message_id = (await state.get_data())["broadcast_message_id"]
    await state.set_state(BotState.admin)
    await message.answer("📢 Рассылка запущена. Пришлю отчёт по окончании.", reply_markup=buttons.main_admin_kb(message.from_user.id))
    # В фоне, чтобы бот продолжал отвечать пользователям
    _task = asyncio.create_task(send_broadcast(message.bot, message.chat.id, message_id))


async def send_broadcast(bot: Bot, admin_id: int, message_id: int) -> None:
    sent = blocked = failed = 0
    markup = buttons.broadcast_kb()

    for user_id in database.get_subscribers():
        for attempt in range(3):
            try:
                await bot.copy_message(user_id, admin_id, message_id, reply_markup=markup)
                sent += 1
            except TelegramRetryAfter as e:
                if attempt < 2:
                    await asyncio.sleep(e.retry_after)
                    continue
                failed += 1
            except TelegramForbiddenError:
                database.set_subscriber_blocked(user_id)
                blocked += 1
            except TelegramAPIError as e:
                logging.warning("Рассылка, пользователь %s: %s", user_id, e)
                failed += 1
            break
        await asyncio.sleep(0.05)  # около 20 сообщений в секунду

    await bot.send_message(
        admin_id,
        f"✅ Рассылка завершена\n\nДоставлено: {sent}\nЗаблокировали бота: {blocked}\nОшибки: {failed}",
    )
