import asyncio
import logging
import os
import sys
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
import constants
from bot.database import database


import bot.handlers.admin as admin_handlers
import bot.handlers.user as user_handlers
import bot.handlers.main as main_handlers
from bot.handlers.main import BotState, EditBot

dp = Dispatcher(storage=MemoryStorage())

@dp.message(CommandStart())
async def bot_command_start_handler(message: Message, state: FSMContext) -> None:
    await main_handlers.command_start_handler(message, state)

@dp.message(F.text == "clearbotstate404")
async def bot_cancel_handler(message: Message, state: FSMContext) -> None:
   await main_handlers.clear_state(message, state)

        
@dp.message(F.text == "Отменить")
async def bot_cancel_handler(message: Message, state: FSMContext) -> None:
     await main_handlers.cancel_handler(message, state)

@dp.message(F.text == "👤 Личный кабинет")
async def bot_profile_handler(message: Message, state: FSMContext):
    data = database.get_access_by_id(message.from_user.id)
    user_id = data  
    # if user_id == message.from_user.id or message.from_user.id == constants.owner or message.from_user.id == constants.owner2 or message.from_user.id == constants.owner3:
    await main_handlers.profile_handler(message, state)
    # else: 
        # await message.answer(f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> У вас нет доступа\n\nДля получения обращайтесь к администратору @{constants.bot_admin}")
 
@dp.message(F.text == "Пополнение")
async def bot_replenish_handler(message: Message, state: FSMContext):
    data = database.get_access_by_id(message.from_user.id)
    user_id = data    
    # if user_id == message.from_user.id or message.from_user.id == constants.owner or message.from_user.id == constants.owner2 or message.from_user.id == constants.owner3:
    await main_handlers.replenish_handler(message, state)
    # else:
    # await message.answer(f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> У вас нет доступа\n\nДля получения обращайтесь к администратору @{constants.bot_admin}")
            
@dp.message(F.text == "Вывод") 
async def bot_withdraw_handler(message: Message, state: FSMContext):
    data = database.get_access_by_id(message.from_user.id)
    user_id = data     
    # if user_id == message.from_user.id or message.from_user.id == constants.owner or message.from_user.id == constants.owner2 or message.from_user.id == constants.owner3:
    await main_handlers.withdraw_handler(message, state)
    # else:
        # await message.answer(f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> У вас нет доступа\n\nДля получения обращайтесь к администратору @{constants.bot_admin}")
            
@dp.message(F.text == "🏆 Розыгрыши" or 'contests')
async def bot_contest_handler(message: Message, state: FSMContext):
     await main_handlers.contest_handler(message, state) 
    
@dp.message(F.text == "Инструкция")
async def bot_instruction_handler(message: Message, state: FSMContext):
     await main_handlers.instruction_handler(message, state)




# ADMIN 
@dp.message(F.text == "⚙️ Настройки")
async def admin_handler(message: Message, state: FSMContext):
     if message.chat.id != constants.replenish_chat_id and message.chat.id != constants.withdraw_chat_id and message.chat.id != constants.channel:
       await admin_handlers.admin_handler(message, state) 

@dp.message(BotState.admin)
async def admin_options_handler(message: Message, state: FSMContext):
    await admin_handlers.admin_ops(message, state) 

@dp.message(EditBot.waiting_for_bot_status)
async def admin_bot_status_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_bot_status(message, state) 
    
@dp.message(EditBot.waiting_for_admin)
async def bot_admin_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_admin(message, state)

@dp.message(EditBot.waiting_for_props_select)
async def bot_props_slect_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_props_select(message, state)

@dp.message(EditBot.waiting_for_props)
async def bot_props_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_props(message, state)

@dp.message(EditBot.waiting_for_new_props)
async def bot_new_props_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_new_props(message, state)
        
    
@dp.message(EditBot.waiting_for_props_name)
async def bot_props_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_props_name(message, state)    
    
@dp.message(EditBot.waiting_for_props_edit_or_delete)
async def bot_props_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_props_edit_or_delete(message, state)

@dp.message(EditBot.waiting_for_photo, F.photo)
async def bot_qr_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_photo(message, state)


@dp.message(EditBot.waiting_for_access)
async def bot_access_handler(message: Message, state: FSMContext):
    await admin_handlers.access_handler(message, state)

@dp.message(EditBot.waiting_for_access_give)
async def bot_access_give_handler(message: Message, state: FSMContext):
    await admin_handlers.give_access(message, state)


@dp.message(EditBot.waiting_for_access_delete)
async def bot_access_delete_handler(message: Message, state: FSMContext):
    await admin_handlers.delete_access(message, state)




# @dp.message(EditBot.waiting_for_new_props)
# async def bot_new_props_handler(message: Message, state: FSMContext):
#     await admin_handlers.handle_new_props(message, state)

@dp.message(EditBot.waiting_for_contest_photo)
async def bot_new_contest_photo_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_photo_for_contest(message, state)

@dp.message(EditBot.waiting_for_contest_title)
async def bot_new_contest_title_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_title_for_contest(message, state)

@dp.message(EditBot.waiting_for_contest_description)
async def bot_new_contest_title_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_description_for_contest(message, state)

@dp.message(BotState.set_contest_winner)
async def bot_contest_winner_handler(message: Message, state: FSMContext):
    await admin_handlers.handle_contest_winner(message, state)

# USER WITHDRAW
@dp.callback_query(BotState.withdraw)
async def bot_withdraw_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await user_handlers.withdraw_query_handler(callback, state)


@dp.message(BotState.withdraw_props)
async def bot_withdraw_props_handler(message: Message, state: FSMContext) -> None:
    await user_handlers.withdraw_props_handler(message, state)

@dp.message(BotState.withdraw_id)
async def bot_withdraw_id_handler(message: Message, state: FSMContext) -> None:
    await user_handlers.withdraw_id_handler(message, state)

@dp.message(BotState.withdraw_sum)
async def bot_withdraw_sum_handler(message: Message, state: FSMContext) -> None:
    await user_handlers.withdraw_sum_handler(message, state)
            

@dp.message(BotState.withdraw_code)
async def bot_withdraw_code_handler(message: Message, state: FSMContext) -> None:
    await user_handlers.withdraw_code_handler(message, state)   
# 


# USER REPLENISH 
@dp.callback_query(BotState.replenish)
async def bot_replenish_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await user_handlers.replenish_query_handler(callback, state)
            
@dp.message(BotState.replenish_id)
async def bot_replenish_id_handler(message: Message, state: FSMContext) -> None:
    await user_handlers.replenish_id_handler(message, state)
            
@dp.message(BotState.replenish_sum)
async def bot_replenish_sum_handler (message: Message, state: FSMContext) -> None: 
    await user_handlers.replenish_sum_handler(message, state)
          
@dp.message(BotState.replenish_check, F.photo)
async def bot_check_handler(message: Message, state: FSMContext):
    await user_handlers.replenish_check_handler(message, state)

@dp.callback_query(BotState.contest)
async def bot_contest_participate_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await user_handlers.pariticipate_contest_query_handler(callback, state)


@dp.message(BotState.contest_participate)
async def bot_contest_participate_get_user_answer(message: Message, state: FSMContext) -> None:
    await user_handlers.participate_contest_get_user_answer_handler(message, state)




@dp.callback_query(lambda c: c.data == "subscribe")
async def query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await main_handlers.check_subscruibe_query_handler(callback, state)

@dp.callback_query(lambda c: c.data == "accept")
async def query_handler(callback: CallbackQuery) -> None:
    await main_handlers.accept_replenish_query_handler(callback)

@dp.callback_query(lambda c: c.data == "cancel")
async def query_handler(callback: CallbackQuery) -> None:    
    await main_handlers.cancel_replenish_query_handler(callback)   
       
@dp.callback_query(lambda c: c.data == "waccept")
async def query_handler(callback: CallbackQuery) -> None:    
    await main_handlers.accept_withdraw_query_handler(callback)

       
@dp.callback_query(lambda c: c.data == "wcancel")
async def query_handler(callback: CallbackQuery) -> None:    
    await main_handlers.cancel_withdraw_query_handler(callback)
       
# 
            
            
                        
async def main() -> None:
    load_dotenv('.env')
    
    TOKEN = os.getenv("TOKEN")
    
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main(), debug=True)
    
    