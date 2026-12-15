import constants
from bot.database import database
from bot.keyboards import buttons
from aiogram import html
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import math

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



async def clear_state(message: Message, state: FSMContext) -> None:
    await state.clear()
    payment = database.get_user_current_payment(message.chat.id)
    database.update_payment_status_by_id(payment[4])
    await message.answer("Очищено")

async def command_start_handler(message: Message, state: FSMContext) -> None:
    payed = 0
    if payed == 1:
        await message.answer("Не оплачено!")
    else:
        data = database.get_bot_data()
        bot_status = data["status"]
        access_id = database.get_access_by_id(message.from_user.id)
        user_access_id = access_id  
        if bot_status == "ACTIVE":
            user_payment = database.get_user_current_payment(message.chat.id)
            payment = None
            withdraw = None
            if user_payment:
             payment = database.get_payment_by_id(user_payment[4])
             withdraw = database.get_withdraw_by_id(user_payment[4])
            if(payment and payment[7] == "pending" or withdraw and withdraw[9] == "pending"):
              await message.answer("У вас уже есть необработанная заявка. Дождитесь ответа системы!")
            else:     
              status = await message.bot.get_chat_member(constants.channel, message.chat.id)
              if status.status != "left" and message.chat.id != constants.replenish_chat_id and message.chat.id != constants.withdraw_chat_id and message.chat.id != constants.channel:
            # if user_access_id == message.from_user.id or message.from_user.id == constants.owner or message.from_user.id == constants.owner2 or message.from_user.id == constants.owner3:
                await state.clear()
                await message.answer(f"<tg-emoji emoji-id='5199885118214255386'>👋</tg-emoji> Здравствуйте, {html.bold(message.from_user.full_name)}!\n\n<tg-emoji emoji-id='5787537876686213037'>⚡</tg-emoji> Пополнение/Вывод: 0%\n<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Работаем 24/7\n<tg-emoji emoji-id='5296459734197503138'>✅</tg-emoji> Все ваши транзакции защищены финансовой службой MELBET!\n\n<tg-emoji emoji-id='5312365458383474419'>❓</tg-emoji> Служба поддержки: @" + constants.bot_admin, reply_markup=buttons.main_kb(message.from_user.id))
            # else:
                #    await message.answer(f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> У вас нет доступа\n\nДля получения обращайтесь к администратору @{constants.bot_admin}")
              else:
               await message.answer("Что-бы продолжить подпишитесь на канал", reply_markup=buttons.subscribe_kb())
        elif bot_status == "OFF":
            user_id = message.from_user.id
            if user_id == constants.owner or user_id == constants.owner2 or user_id == constants.owner3:
                await message.answer("<tg-emoji emoji-id='5447445388183222331'>🥱</tg-emoji> Бот временно не работает", reply_markup=buttons.main_admin_kb())
                await state.set_state(BotState.admin)
            else:    
             await message.answer("<tg-emoji emoji-id='5447445388183222331'>🥱</tg-emoji> Бот временно не работает")

async def cancel_handler(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state != BotState.waiting_response:
     await command_start_handler(message, state)
    else:
     await message.answer("<tg-emoji emoji-id='5258079378159453410'>✈️</tg-emoji> Пожалуйста дождитесь финального ответа системы!")
     
async def profile_handler(message: Message, state: FSMContext):
    data = database.get_bot_data()
    bot_status = data["status"]
    if bot_status == "ACTIVE":
        user_payment = database.get_user_current_payment(message.chat.id)
        payment = None
        withdraw = None
        if user_payment:
         payment = database.get_payment_by_id(user_payment[4])
         withdraw = database.get_withdraw_by_id(user_payment[4])
        if(payment and payment[7] == "pending" or withdraw and withdraw[9] == "pending"):
          await message.answer("У вас уже есть необработанная заявка. Дождитесь ответа системы!")
        else:  
         user = database.get_user_data(message.chat.id)
         if user:
          status = await message.bot.get_chat_member(constants.channel, message.chat.id)   
          points = database.get_user_points(message.chat.id) or 0
          payments = database.get_user_payments(message.chat.id)
          withdraws = database.get_user_withdraws(message.chat.id)
          replenish_sum = 0
          withdraws_sum = 0
          withdraws_count = len(withdraws) or 0
          if withdraws:
              for i in withdraws:
                  withdraws_sum += i[5]
          if payments:
           for i in payments:
              replenish_sum += i[5]
          if points or withdraws_count > 0:
             level = math.floor((points / 100) * replenish_sum / 100)
             await message.answer(f"--------- {html.bold(message.from_user.full_name)} ---------\n<tg-emoji emoji-id='5309762875705823313'>✅</tg-emoji> Статус: {'<b>Админ</b>' if status.status == 'administrator' or status.status == 'creator' else 'Пользователь'}\n<tg-emoji emoji-id='5312014881677934423'>➕</tg-emoji> Уровень: {level}\n\n<tg-emoji emoji-id='5293994405789718969'>◻️</tg-emoji> MELBET ID: {html.code(user or 0)}\n<tg-emoji emoji-id='5310191758255099001'>👛</tg-emoji> Пополнения: {points}\nСумма пополнений: {replenish_sum}\n\n<tg-emoji emoji-id='5309771942381785364'>🏪</tg-emoji> Выводы: {withdraws_count}\nСумма выводов: {withdraws_sum}", reply_markup=buttons.main_kb(message.from_user.id))
          else:
             await message.answer("Нет данных", reply_markup=buttons.main_kb(message.from_user.id))
         else:
          await message.answer("Нет данных", reply_markup=buttons.main_kb(message.from_user.id))
    elif bot_status == "OFF":
        user_id = message.from_user.id
        if user_id == constants.owner or user_id == constants.owner2 or user_id == constants.owner3:
            await message.answer("<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Бот временно не работает", reply_markup=buttons.main_admin_kb())
            await state.set_state(BotState.admin)
        else:    
         await message.answer("<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Бот временно не работает")
     
async def replenish_handler(message: Message, state: FSMContext):
    data = database.get_bot_data()
    bot_status = data["status"]
    if bot_status == "ACTIVE":
        user_payment = database.get_user_current_payment(message.chat.id)
        payment = None
        withdraw = None
        if user_payment:
         payment = database.get_payment_by_id(user_payment[4])
         withdraw = database.get_withdraw_by_id(user_payment[4])
        if(payment and payment[7] == "pending" or withdraw and withdraw[9] == "pending"):
          await message.answer("У вас уже есть необработанная заявка. Дождитесь ответа системы!")
        else: 
        #  status = await message.bot.get_chat_member(constants.channel, message.chat.id)
        #  if status.status == "kicked":
            #  await message.answer("Вы были заблокировны")
        #  else:
        #   if status.status != "left" and message.chat.id != constants.replenish_chat_id and message.chat.id != constants.withdraw_chat_id and message.chat.id != constants.channel:    
           await state.set_state(BotState.replenish)
           await message.answer("<tg-emoji emoji-id='5406745015365943482'>⬇️</tg-emoji>", reply_markup=buttons.main_cancel_kb())  
           props = database.get_props()    
           await message.answer("Выберите способ пополнения:", reply_markup=buttons.main_inline_replenish_kb(props))
        #   else:
        #    await message.answer("Что-бы продолжить подпишитесь на канал", reply_markup=buttons.subscribe_kb())
    elif bot_status == "OFF":
        user_id = message.from_user.id
        if user_id == constants.owner or user_id == constants.owner2 or user_id == constants.owner3:
            await message.answer("<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Бот временно не работает", reply_markup=buttons.main_admin_kb())
            await state.set_state(BotState.admin)
        else:    
         await message.answer("<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Бот временно не работает")
      
async def withdraw_handler(message: Message, state: FSMContext):
    data = database.get_bot_data()
    bot_status = data["status"]
    if bot_status == "ACTIVE":
        user_payment = database.get_user_current_payment(message.chat.id)
        payment = None
        withdraw = None
        if user_payment:
         payment = database.get_payment_by_id(user_payment[4])
         withdraw = database.get_withdraw_by_id(user_payment[4])
        if(payment and payment[7] == "pending" or withdraw and withdraw[9] == "pending"):
          await message.answer("У вас уже есть необработанная заявка. Дождитесь ответа системы!")
        else: 
        #  status = await message.bot.get_chat_member(constants.channel, message.chat.id)
        #  if status.status == "kicked":
            #  await message.answer("Вы были заблокировны")
        #  else:
        #   if status.status != "left" and message.chat.id != constants.replenish_chat_id and message.chat.id != constants.withdraw_chat_id and message.chat.id != constants.channel:
           await state.set_state(BotState.withdraw)
           await message.answer("<tg-emoji emoji-id='5309771942381785364'>🏪</tg-emoji>", reply_markup=buttons.main_cancel_kb())
           await message.answer("Выберите способ вывода:", reply_markup=buttons.main_inline_withdraw_kb())
        #   else:
        #    await message.answer("Что-бы продолжить подпишитесь на канал", reply_markup=buttons.subscribe_kb())
    elif bot_status == "OFF":
        user_id = message.from_user.id
        if user_id == constants.owner or user_id == constants.owner2 or user_id == constants.owner3:
            await message.answer("<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Бот временно не работает", reply_markup=buttons.main_admin_kb())
            await state.set_state(BotState.admin)
        else:    
         await message.answer("<tg-emoji emoji-id='5323772371830588991'>🫡</tg-emoji> Бот временно не работает")
         

async def check_subscruibe_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
    status = await callback.message.bot.get_chat_member(constants.channel, callback.message.chat.id)
    
    if status.status != "left":
       await command_start_handler(message=callback.message, state=state)
    else:
        await callback.bot.answer_callback_query(callback_query_id=callback.id, text='Вы не подписались!')

async def accept_replenish_query_handler(callback: CallbackQuery) -> None:
    payment_id = callback.message.text
     
    payment = database.get_payment_by_id(payment_id)
    
    user_chat_id = payment[2]
    xid = payment[4]
    amount = payment[5]
    method = payment[6]
    
    database.update_user_points(user_chat_id)
    database.update_payment_status_by_id(payment_id)
              
    await callback.message.bot.send_message(user_chat_id, f'<tg-emoji emoji-id="5312326644764018054">✅</tg-emoji> Завка №{payment_id} была успешно обработана.\n\n<tg-emoji emoji-id="5310191758255099001">👛</tg-emoji> Сумма: {amount}\n<tg-emoji emoji-id="5296459734197503138">✅</tg-emoji> MELBET ID: {xid}\n<tg-emoji emoji-id="5309762875705823313">✅</tg-emoji> Метод: {method}', reply_markup=buttons.main_kb(callback.message.from_user.id))
    await callback.message.edit_reply_markup(None)
    await callback.message.edit_text("Одобрен")
       
async def cancel_replenish_query_handler(callback: CallbackQuery) -> None:  
    payment_id = callback.message.text
    
    payment = database.get_payment_by_id(payment_id)
    user_chat_id = payment[2]   
    database.delete_payment(payment_id)
       
    await callback.message.bot.send_message(user_chat_id, f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> Заявка №{payment_id} была отклонена. Проверьте MELBET ID или ЧЕК который вы отправили.\n\nСлужба поддержки: @" + constants.bot_admin, reply_markup=buttons.main_kb(callback.message.from_user.id))
    await callback.message.edit_reply_markup(None)
    await callback.message.edit_text("Отклонён")

async def accept_withdraw_query_handler(callback: CallbackQuery) -> None:
    payment_id = callback.message.text 
    
    payment = database.get_withdraw_by_id(payment_id)
    
    user_chat_id = payment[2]
    xid = payment[4]
    amount = payment[5]
    code = payment[6]
    method = payment[7]
    props = payment[8] 
    
    database.update_withdraw_status_by_id(payment_id) 
    await callback.message.bot.send_message(user_chat_id, f'<tg-emoji emoji-id="5312326644764018054">✅</tg-emoji> Заявка №{payment_id} была успешно обработана.\n\n<tg-emoji emoji-id="5310191758255099001">👛</tg-emoji> Сумма: {amount}\n<tg-emoji emoji-id="5296459734197503138">✅</tg-emoji> MELBET ID: {xid}\n<tg-emoji emoji-id="5309762875705823313">✅</tg-emoji> Метод: {method}\n<tg-emoji emoji-id="5379739107117249396">🫡</tg-emoji> MELBET Код: {code}\n<tg-emoji emoji-id="5309771942381785364">🏪</tg-emoji> Реквизиты: {props}', reply_markup=buttons.main_kb(callback.message.from_user.id))
    await callback.message.edit_reply_markup(None)
    await callback.message.edit_text("Одобрен")

async def cancel_withdraw_query_handler(callback: CallbackQuery) -> None:    
    payment_id = callback.message.text
    payment = database.get_withdraw_by_id(payment_id)
    user_chat_id = payment[2]
       
    database.delete_withdraw(payment_id)
       
    await callback.message.bot.send_message(user_chat_id, f"<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> Заявка №{payment_id} была отклонена. Проверьте MELBET ID или НОМЕР который вы отправили.\n\nСлужба поддержки: @" + constants.bot_admin, reply_markup=buttons.main_kb(callback.message.from_user.id))
    await callback.message.edit_reply_markup(None)
    await callback.message.edit_text("Отклонён")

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

async def instruction_handler(message: Message, state: FSMContext):
    await message.answer("Инструкция", reply_markup=buttons.main_kb(message.from_user.id))