import os 
import asyncio
import random
from bot.handlers.main import BotState
from aiogram import html
from aiogram.types import CallbackQuery, Message, FSInputFile
from aiogram.fsm.context import FSMContext
from bot.database import database
from bot.keyboards import buttons
import constants

IMG_DIR = "bot/images"
os.makedirs(IMG_DIR, exist_ok=True)

async def replenish_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
 data = database.get_props()
 for col in data:
    name = col[1]
    if callback.data == name:
        await state.set_state(BotState.replenish_id)
        await callback.message.edit_reply_markup(None)
        
        if(callback.data == name):
            await state.update_data(replenish=name)   
        
        xid = database.get_user_data(callback.message.chat.id)
        if xid:
         await callback.message.answer("<tg-emoji emoji-id='5877465816030515018'>🔗</tg-emoji> Введите ID(Номер счёта) MELBET!", reply_markup=buttons.main_id_kb(xid))
        else:
         await callback.message.answer("<tg-emoji emoji-id='5877465816030515018'>🔗</tg-emoji> Введите ID(Номер счёта) MELBET!", reply_markup=buttons.main_cancel_kb())

async def replenish_id_handler(message: Message, state: FSMContext) -> None:
        if message.text.isdigit():
            id_length = len(message.text)
            if id_length > 6:
                await state.update_data(user_xbet_id=message.text)
                await state.set_state(BotState.replenish_sum)
                await message.answer("<tg-emoji emoji-id='5309795500277403547'>💰</tg-emoji> Введите сумму пополнения СОМ\n<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji> Минимальная: 50\n<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji> Максимальная: 100 000", reply_markup=buttons.main_cancel_kb())
            else:
                await message.answer("Слишком короткий ID")
        else:
            await message.answer("Укажите правильный ID (только цифры).")

async def replenish_sum_handler (message: Message, state: FSMContext) -> None: 
    try: 
     if message.text.isdigit():
        user_sum = int(message.text)
        if user_sum > 49 and user_sum < 100001:
            
            await state.set_state(BotState.replenish_check)       
            await state.update_data(amount=message.text)
            await message.answer("<tg-emoji emoji-id='5406745015365943482'>⬇️</tg-emoji>")
            
            d = await state.get_data() 
            method = d.get("replenish")  
            data = database.get_props()
            for col in data:
                 name = col[1]
                 props = col[2]
                 if name == method:
                  await message.answer(f"Сумма к оплате: {html.code(message.text)}" + "\n\nРекзвизиты: " + html.code(props) + "\nНажмите чтобы скопировать ☝\n\n<tg-emoji emoji-id='6037193420680729470'>📱</tg-emoji> Отправьте УКАЗАННУЮ СУММУ\nна счёт и ОТПРАВЬТЕ ЧЕК")
            #  random_props = random.choice(all_props) if all_props else None
            asyncio.create_task(timer(message, state))
        else:
            await message.answer("\nМинимальная: 50\nМаксимальная: 100 000")   
     else:
        await message.answer("Введите сумму пополнения!")  
    except TypeError:
        await message.answer("Не отправляйте файлы и т.п") 

async def timer(message: Message, state: FSMContext, duration: int = 600):
    timer_message = await message.answer("⏳ Ждём оплату... Осталось 10:00")
    last_text = "<tg-emoji emoji-id='5312212278374861302'>🐬</tg-emoji> Ждём оплату... Осталось 10:00"

    for remaining in range(duration, 0, -1):
        minutes = remaining // 60
        seconds = remaining % 60
        new_text = f"<tg-emoji emoji-id='5312212278374861302'>🐬</tg-emoji> Ждём оплату... Осталось {minutes}:{seconds:02d}"

        if remaining % 5 == 0 or remaining <= 10:
            if new_text != last_text:
                try:
                    await timer_message.edit_text(new_text)
                    last_text = new_text
                except Exception as e:
                    if "message is not modified" not in str(e):
                        print(f"Ошибка {e}")
                    break

        await asyncio.sleep(1)

        current_state = await state.get_state()
        if current_state is None or current_state != BotState.replenish_check.state:
            await timer_message.delete()
            await message.bot.delete_message(chat_id=message.chat.id, message_id=timer_message.message_id - 1)
            break

    current_state = await state.get_state()
    if current_state == BotState.replenish_check.state:
        await message.answer(
            "<tg-emoji emoji-id='5312212278374861302'>🐬</tg-emoji> Время на оплату вышло. Если вы не отправили чек — операция отменена.",
            reply_markup=buttons.main_kb(message.from_user.id)
        )
        await state.clear()

async def replenish_check_handler(message: Message, state: FSMContext):
    await state.update_data(user_id=message.chat.id)
    
    
    data = await state.get_data()
    xid = data.get("user_xbet_id")
    method = data.get("replenish")
    amount = data.get("amount")
    
    
    random_id = random.randint(100000, 999999)
    payment_id = database.generate_unique_id(random_id)
    
    database.update_user(message.chat.id, message.from_user.username, xid)
    database.update_payment_history(payment_id, message.chat.id, message.from_user.username, xid, amount, method)
    
    await(message.answer(f"<tg-emoji emoji-id='5258274739041883702'>🔍</tg-emoji> Заявка {payment_id} в расмотрении...\n<tg-emoji emoji-id='5312161417372142817'>🍑</tg-emoji> Вы получите уведомление о зачислении средств\n\nВ случае неполадок → @{constants.bot_admin}", reply_markup=None))
    
    database.update_user_current_payment(message.chat.id, payment_id)
     
    await message.bot.forward_message(constants.replenish_chat_id, message.chat.id, message.message_id)
    if message.from_user.username != None:
     await message.bot.send_message(constants.replenish_chat_id, f"Пользователь: @{message.from_user.username}\nMELBET ID: {html.code(xid)}\nМетод: {method}\nСумма: {amount}")
    else:
     await message.bot.send_message(constants.replenish_chat_id, f"Пользователь: {message.from_user.first_name}\nMELBET ID: {html.code(xid)}\nМетод: {method}\nСумма: {amount}")    
    await message.bot.send_message(constants.replenish_chat_id, str(payment_id), reply_markup=buttons.main_inline_admin_replenish_kb())
    await state.set_state(BotState.waiting_response)




# ----------------------------------------------------------------------------------------------------


async def withdraw_query_handler(callback: CallbackQuery, state) -> None:
    if callback.data == "withdraw1" or callback.data == "withdraw2" or callback.data == "withdraw3":
        await state.set_state(BotState.withdraw_props)
        await callback.message.edit_reply_markup(None)
        
        if(callback.data == "withdraw1"):
            await state.update_data(withdraw="QR (Любой банк)")
            await callback.message.edit_text("Метод вывода: " + "QR (Любой банк)")
            await callback.message.answer("Отправьте <tg-emoji emoji-id='5309771942381785364'>🏪</tg-emoji> в виде фото (файлы не принимаются)")
        if(callback.data == "withdraw2"):
            await state.update_data(withdraw="QR")
            await callback.message.edit_text("Метод вывода: " + "QR")
            await callback.message.answer_photo("Отправьте свой QR")
        if(callback.data == "withdraw3"):
            await state.update_data(withdraw="По номеру карты")
            await callback.message.edit_text("Метод вывода: " + "По номеру карты")
            await callback.message.answer("Введите номер кошелка")

async def withdraw_props_handler(message: Message, state: FSMContext) -> None:
      try:    
       if message.photo:
        photo = message.photo[-1]
        file = await message.bot.get_file(photo.file_id)
        new_path = os.path.join(IMG_DIR, f"{message.from_user.id}.jpg")
        xid = database.get_user_data(message.chat.id)
        if xid:
            await message.bot.download_file(file.file_path, destination=new_path)
            await message.answer("Введите ID(Номер счёта) MELBET!", reply_markup=buttons.main_id_kb(xid))
            await state.set_state(BotState.withdraw_id)
        else:
            await message.answer("<tg-emoji emoji-id='5422858869372104873'>🙅‍♂️</tg-emoji> Вывод доступен только тем пользователям, которые\nосуществляли пополнение через нашего бота", reply_markup=buttons.main_kb(message.from_user.username))
            state.clear()
       else: 
          await message.answer("Пожалуйста загрузите фотографию", reply_markup=buttons.main_cancel_kb())
      except Exception:
          await message.answer("Exception error! Try again")

async def withdraw_id_handler(message: Message, state: FSMContext) -> None:
      if message.text.isdigit():
            id_length = len(message.text)
            if id_length > 6:
                await state.update_data(user_xbet_id=message.text)
                await state.set_state(BotState.withdraw_sum)
                
                await message.answer("<tg-emoji emoji-id='5309795500277403547'>💰</tg-emoji> Укажите сумму вывода СОМ.\n<tg-emoji emoji-id='5219943216781995020'>⚡</tg-emoji> Минимальная: 150", reply_markup=buttons.main_cancel_kb())
            else:
                await message.answer("Слишком короткий код")
      else:
            await message.answer("Укажите правильный ID (только цифры).")           

async def withdraw_sum_handler(message: Message, state: FSMContext) -> None:
    if message.text.isdigit():
        user_sum = int(message.text)
        if user_sum > 149:
            await state.update_data(user_sum=message.text)
            await state.set_state(BotState.withdraw_code)
            
            await message.answer(f"Заходим<tg-emoji emoji-id='5379739107117249396'>🫡</tg-emoji>👇🏻\n<tg-emoji emoji-id='5309974037772928528'>⚙️</tg-emoji> 1. Настройки!\n<tg-emoji emoji-id='5454074580010295588'>🔄</tg-emoji> 2. Вывести со счета!\n<tg-emoji emoji-id='5454074580010295588'>🔄</tg-emoji> 3. Наличными \n<tg-emoji emoji-id='5454074580010295588'>🔄</tg-emoji> 4. Сумму для Вывода!\n(Выбираем адрес, Mobcash)\n<tg-emoji emoji-id='5465542769755826716'>✅</tg-emoji> 5. Подтвердить\n<tg-emoji emoji-id='5454419255430767770'>📎</tg-emoji> 6. Получить Код!\n<tg-emoji emoji-id='5258079378159453410'>✈️</tg-emoji> 7. Отправить его нам")
            await message.answer("Введите код от MELBET", reply_markup=buttons.main_cancel_kb())
        else:
            await message.answer("Мимиальная сумма вывода 150 СОМ")             

async def withdraw_code_handler(message: Message, state: FSMContext) -> None:
    length = len(message.text)
    if(length > 3):
        await state.update_data(code=message.text)
        await state.update_data(user_id=message.chat.id)
        
        data = await state.get_data()
        method = data.get("withdraw")
        props = "QR"
        xid = data.get("user_xbet_id")
        amount = data.get("user_sum")
        code = message.text
        username = message.from_user.username
        
        random_id = random.randint(100000, 999999)
        payment_id = database.generate_unique_id(random_id)
        
        database.update_user_current_payment(message.chat.id, payment_id)
        database.update_withdraw_history(payment_id, message.chat.id, username, xid, amount, code, method, props)
        
        
        await(message.answer(f"<tg-emoji emoji-id='5258274739041883702'>🔍</tg-emoji> Заявка {payment_id} в расмотрении...\n<tg-emoji emoji-id='5312161417372142817'>🍑</tg-emoji> Вы получите уведомление о зачислении средств\n\nВ случае неполадок → @{constants.bot_admin}", reply_markup=None))
        

        path = os.path.join(IMG_DIR, f"{message.from_user.id}.jpg")
        photof = FSInputFile(path)
        if message.from_user.username != None:
         await message.bot.send_photo(chat_id=constants.withdraw_chat_id, photo=photof, caption=f"{html.bold('ЗАПРОС НА ВЫВОД')}\n\nПользователь: @{username}\nМетод: {method}\nРеквизит: {html.code(props)}\nMELBET ID: {html.code(xid)}\nКод: {html.code(code)}\nСумма: {amount}")
         os.remove(path)
        else:
         await message.bot.send_photo(chat_id=constants.withdraw_chat_id, photo=photof, caption=f"{html.bold('ЗАПРОС НА ВЫВОД')}\n\nПользователь: @{message.from_user.first_name}\nМетод: {method}\nРеквизит: {html.code(props)}\nMELBET ID: {html.code(xid)}\nКод: {html.code(code)}\nСумма: {amount}")   
         os.remove(path)        
        await message.bot.send_message(constants.withdraw_chat_id, str(payment_id), reply_markup=buttons.main_inline_admin_withdraw_kb())
        await state.set_state(BotState.waiting_response)            
        
        
# async def pariticipate_contest_query_handler(callback: CallbackQuery, state: FSMContext) -> None:
#     if callback.data == "participate":
#      await state.set_state(BotState.contest_participate)
#      await callback.message.edit_reply_markup(None)
#      await callback.message.answer("Ваш ответ:\n(Учитывайте что у вас только один шанс. Ответ изменить нельзя❗)", reply_markup=buttons.main_cancel_kb())

# async def participate_contest_get_user_answer_handler(message: Message, state: FSMContext) -> None:
#      contest = database.get_active_contest()
#      chat_id = message.chat.id
#      contest_id = contest[0]
#      user_answer = message.text
#      username = f"@{message.from_user.username}"
#      full_name = message.from_user.full_name
#      database.insert_to_or_create_table_for_current_contest(contest_id, chat_id, username, full_name, user_answer)
#      await message.answer("Ответ принят. В случае выигрыша бот оповестит вас. Удачи 💲", reply_markup=buttons.main_kb(message.from_user.username))
#      await state.clear()  