import os
import re
from aiogram.types import Message, FSInputFile
from aiogram.fsm.context import FSMContext
import constants
from bot.handlers.main import BotState, EditBot
from bot.keyboards.buttons import main_admin_kb
from bot.keyboards.buttons import main_cancel_kb
from bot.keyboards.buttons import main_admin_props_kb
from bot.keyboards.buttons import main_admin_props_edit_kb
from bot.keyboards.buttons import main_kb
from bot.keyboards.buttons import access_kb
import bot.database.database as database
import aiohttp

DB_PATH = "ocean.db"
IMG_DIR = "bot/images"

os.makedirs(IMG_DIR, exist_ok=True)



async def check_username_exists(username: str) -> bool:
    username = username.lstrip('@')
    url = f"https://t.me{username}"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            html = await response.text()
            # Если юзера нет, Telegram пишет "If you have Telegram, you can contact..."
            # Если юзер есть, на странице будет кнопка "Send Message"
            return True

async def access_handler(message: Message, state: FSMContext):
    if message.text == "Дать доступ":
        await state.set_state(EditBot.waiting_for_access_give)  
        await message.answer("Введите id пользователя telegram: \n\n<a href='tg-user.id'>Узнать id</a>", reply_markup=main_cancel_kb())
    if message.text == "Убрать доступ":
        await state.set_state(EditBot.waiting_for_access_delete)  
        await message.answer("Введите id пользователя telegram: \n\n<a href='tg-user.id'>Узнать id</a> ", reply_markup=main_cancel_kb())

async def give_access(message: Message, state: FSMContext):
    try:
      if isinstance(int(message.text), int) and int(message.text) > 0:
        try:            
            # user_chat = await message.bot.get_chat_member(chat_id=constants.channel, user_id=message.text)
            # if user_chat.status:
               database.give_access(message.text)
               await message.answer("Доступ выдан", reply_markup=main_admin_kb()) 
               await state.set_state(BotState.admin)  
            # else:
            #    await message.answer("Доступ можно выдавать только тем кто состоит в канале", reply_markup=main_admin_kb()) 
        except:
            await message.answer("Ошибка, данный пользователь уже добавлен или введён несуществующий id", reply_markup=access_kb())
            await state.set_state(EditBot.waiting_for_access)
      else:
            await message.answer("Введите id пользователя telegram:  \n\n<a href='tg-user.id'>Узнать id</a>", reply_markup=main_cancel_kb())
    except:
            await message.answer("Введите id пользователя telegram:  \n\n<a href='tg-user.id'>Узнать id</a>", reply_markup=main_cancel_kb())

async def delete_access(message: Message, state:FSMContext):
 try:
    if isinstance(int(message.text), int) and int(message.text) > 0:
     try :            
         database.delete_access(message.text)
         await message.answer("Доступ убран",  reply_markup=main_admin_kb())  
         await state.set_state(BotState.admin)
     except:
        await message.answer("Ошибка, данный пользователь уже добавлен или введён несуществующий id", reply_markup=access_kb())
        await state.set_state(EditBot.waiting_for_access)
    else:
        await message.answer("Введите id пользователя telegram:  \n\n<a href='tg-user.id'>Узнать id</a>", reply_markup=main_cancel_kb())
 except:
        await message.answer("Введите id пользователя telegram:  \n\n<a href='tg-user.id'>Узнать id</a>", reply_markup=main_cancel_kb())



async def send_info(message: Message):
    if message.from_user.id == constants.owner or message.from_user.id == constants.owner2 or message.from_user.id == constants.owner3:
     data = database.get_bot_data()
     admin = data["admin"]
     props = database.get_props()
    
     await message.answer(f"Поддержка: @{admin}",reply_markup=main_admin_kb())
     await message.answer("Реквизиты: ",reply_markup=main_admin_kb())
     for col in props:   
      await message.answer(f"{col[1]} {col[2]}",reply_markup=main_admin_kb())


async def handle_admin(message: Message, state: FSMContext):
    new_admin = message.text
    if re.search(r'[A-Za-z0-9]', new_admin):
        database.update_admin(new_admin)
        constants.bot_admin = new_admin
        await message.answer(f"Служба поддержки обновлена и сохранена. Новый admin: {constants.bot_admin}", reply_markup=main_admin_kb())
        await state.set_state(BotState.admin)
    else:
        await message.answer("Произошла ошибка при обновлении данных. Попробуйте снова.", reply_markup=main_admin_kb())

async def handle_props_select(message: Message, state: FSMContext):
    data = database.get_props()
    for col in data:
        props_id = col[0]
        name = col[1]
        props = col[2]
        if name + " " + props == message.text:
            await state.set_state(EditBot.waiting_for_new_props)
            await state.update_data(props_id=props_id)
            await message.answer("Введите новое значение, имя:", reply_markup=main_admin_props_edit_kb())

async def handle_props_name(message: Message, state:FSMContext):
    await message.answer("Номер, номер счета и т.п:", reply_markup=main_cancel_kb())
    await state.set_state(EditBot.waiting_for_props)
    await state.update_data(name=message.text)

async def handle_props(message: Message, state:FSMContext):
    props = message.text
    data = await state.get_data()
    name = data.get("name")
    try:
     if name:
        database.add_props(name, props)
        await state.set_state(BotState.admin)
        await message.answer(f"Реквизит обновлен и сохранен. Новый реквизит: {name} {props}", reply_markup=main_admin_kb())
     else:
        await message.answer("Произошла ошибка при обновлении данных. Попробуйте снова.", reply_markup=main_admin_kb())
    except Exception:
        await message.answer("Ошибка :(")    

async def handle_new_props(message:Message, state: FSMContext):
    if message.text != "Удалить":
     name = message.text    
     await state.update_data(name=name)
     await state.set_state(EditBot.waiting_for_props_edit_or_delete)
     await message.answer("Введите новый реквизит: ")
    else:
        d = await state.get_data()
        props_id = d.get("props_id")
        if props_id is not None:
            database.delete_props(props_id)
            await message.answer("✅ Реквизит успешно удалён.", reply_markup=main_admin_kb())
            await state.set_state(BotState.admin)  
        else:
            await message.answer("❌ Ошибка: ID реквизита не найден.")            

async def handle_props_edit_or_delete(message: Message, state: FSMContext): 
    d = await state.get_data()
    props_id = d.get("props_id")
    name = d.get("name")
    new_props = str(message.text)
    database.update_props(name, props_id, new_props)
    await message.answer(f"Реквизит обновлен и сохранен. Новый реквизит: {new_props}", reply_markup=main_admin_kb())
    await state.set_state(BotState.admin) 
        
        
         
async def handle_photo(message: Message, state: FSMContext):
    photo = message.photo[-1]
    file = await message.bot.get_file(photo.file_id)
   
    new_path = os.path.join(IMG_DIR, f"qr.jpg")
    try:
     await message.bot.download_file(file.file_path, destination=new_path)
     await message.answer("Изображение обновлено и сохранено.", reply_markup=main_admin_kb())
     await state.set_state(BotState.admin)
    except Exception:
     await message.answer("Ошибка при чтении QR. Убедитесь что в изображении нет никаких помех") 

async def handle_photo_for_contest(message: Message, state: FSMContext):
    photo = message.photo[-1]
    file = await message.bot.get_file(photo.file_id)
    
    new_path = os.path.join(IMG_DIR, f"contest.jpg ")
    try:
     await state.set_state(EditBot.waiting_for_contest_title)
     await message.bot.download_file(file.file_path, destination=new_path)
     await message.answer("Введите заголовок:", reply_markup=main_cancel_kb())
    except Exception:
     await message.answer("Ошибка при загрузке изображения. Попробуйте отправить другое")

async def handle_title_for_contest(message: Message, state: FSMContext):
    await state.update_data(title=message.text)   
    await state.set_state(EditBot.waiting_for_contest_description)
    await message.answer("Введите описание:")

async def handle_description_for_contest(message: Message, state: FSMContext):
    data = await state.get_data()   
    title = data["title"]
    description = message.text
    path = os.path.join(IMG_DIR, "contest.jpg")
    if os.path.exists(path):
        photo = FSInputFile(path)   
        await message.answer_photo(photo, reply_markup=main_kb(message.from_user.id))
    await message.answer(f"{title}\n\n{description}")
    database.create_contest(title, description)

async def handle_contest_winner(message: Message, state: FSMContext):
    try:
     contest = database.get_active_contest()
     contest_id = contest[0]
     title = contest[1]
     description = contest[2]
     winner = database.get_current_contest_participant(contest_id, message.text)
     database.update_contest_winner(contest_id, message.text)
     
     await message.answer(f"Победитель: {winner[0]} {winner[1]} ({winner[3]})", reply_markup=main_kb(message.from_user.id))
     await message.bot.send_message(winner[0], "Поздравляем вы победили в розыгрыше! 🎉 \n\nСвяжитесь с администратором для получения приза или дождитесь самого администратора!")
     path = os.path.join("bot/images", "contest.jpg")
     photo = FSInputFile(path)
     winner_username = winner[1] if not winner[1] == "@None" else winner[2]
     await message.bot.send_photo(chat_id=constants.channel, photo=photo, caption=f"{title}\n\n{description}\n\nПобедитель: {winner_username} ({winner[3]})")
     state.clear()
    except Exception as _ex:
     await message.answer("Ошибка :(")
    
async def admin_handler(message: Message, state: FSMContext) -> None:
         await send_info(message)
         await state.set_state(BotState.admin)
         
async def admin_ops(message: Message, state: FSMContext) -> None:
    try:            
        if(message.text == "Редактировать службу поддержки"):
         await state.set_state(EditBot.waiting_for_admin)   
         await message.answer("Введите имя пользователя (@ вводить не нужно!):", reply_markup=main_cancel_kb())
         
        elif(message.text == "Редактировать реквизиты"):
         await state.set_state(EditBot.waiting_for_props_select)
         data = database.get_props()
         await message.answer("Выберите реквизит:", reply_markup=main_admin_props_kb(data))
         
        elif(message.text == "Загрузить другой QR"):
         await state.set_state(EditBot.waiting_for_photo)
         await message.answer("Отправьте фото:", reply_markup=main_cancel_kb())
        
        elif(message.text == "Добавить реквизит"):
         await state.set_state(EditBot.waiting_for_props_name)
         await message.answer("Введите имя (Банк и т.п):", reply_markup=main_cancel_kb())     
                
        elif(message.text == "Объявить розыгрыш"):
          contest = database.get_active_contest()
          await state.set_state(EditBot.waiting_for_contest_photo)
          await message.answer("Отправьте фото:", reply_markup=main_cancel_kb()) 
        
        # elif(message.text == "Опубликовать на канал"):
        #   contest = database.get_active_contest()
        #   title = contest[1]
        #   description = contest[2]
        #   path = os.path.join("bot/images", "contest.jpg")
        #   photo = FSInputFile(path)
        #   await message.bot.send_photo(chat_id=constants.channel, photo=photo, caption=f"{title}\n\n{description}\n\nЧтобы учавствовать нажмите на Учавстовать → 🏆 Розыгрыши", reply_markup=join_contest_url_kb())
        #   await message.answer("✅ Опубликовано", reply_markup=main_kb(message.from_user.id))
    
        # elif(message.text == "Объявить победителя"):
        #   await state.set_state(BotState.set_contest_winner)
          
        #   contest = database.get_active_contest()
        #   contest_id = contest[0]
        #   participants = database.get_current_contest_all_participants(contest_id)
        #   await message.answer("--Список участников--")
        #   for user in participants:
        #       user_id = user[0]
        #       username = user[1] if not user[1] == "@None" else None
        #       if username:
        #        await message.answer(f"Id: {html.code(user_id)} - {username} - {user[2]} - ({user[3]}) {'(Вы)' if user_id == constants.owner or user_id == constants.owner2 else ''}")
        #       else:
        #        await message.answer(f"Id: {html.code(user_id)} - {user[2]} - ({user[3]}) {'(Вы)' if user_id == constants.owner or user_id == constants.owner2 else ''}")
        #   await message.answer("------------------------")        
        #   await message.answer("Введите id одного из участников: ")
        
        # elif(message.text == "Объявить победителя (Честно)"):
        #   contest = database.get_active_contest()
        #   contest_id = contest[0]
        #   title = contest[1]
        #   description = contest[2]  
        #   participants = database.get_current_contest_all_participants(contest_id)
        #   winner = random.choice(participants)
        #   winner_username = winner[1] if not winner[1] == "@None" else winner[2]
        #   await message.bot.send_message(winner[0], "Поздравляем вы победили в розыгрыше! 🎉 \n\nСвяжитесь с администратором для получения приза или дождитесь самого администратора!")
        #   await message.answer(f"Победитель: {winner[0]} {winner[1]} ({winner[3]})", reply_markup=main_kb(message.from_user.id))
          
        #   path = os.path.join("bot/images", "contest.jpg")
        #   photo = FSInputFile(path)
        #   await message.bot.send_photo(chat_id=constants.channel, photo=photo, caption=f"{title}\n\n{description}\n\nПобедитель: {winner_username} ({winner[3]})")
         
        #   database.update_contest_winner(contest_id, str(winner[0]))
        
        # elif(message.text == "Удалить розыгрыш"):
        #   contest = database.get_active_contest()
        #   contest_id = contest[0]
        #   database.delete_contest(contest_id)
        #   await message.answer("Удалено ✅", reply_markup=main_kb(message.from_user.id))           
        elif(message.text == "История"):
            await message.answer("--------Пополнения----------", reply_markup=main_cancel_kb())    
            payments = database.get_all_payments()
            withdraws = database.get_all_withdraws()
            for i in payments:
                payment_id = i[0]
                date = i[1]
                user_id = i[2]
                username = i[3]
                xid = i[4]
                amount = i[5]
                method = i[6]
                
                text = f"Зяавка № {payment_id}\n{date}\n\nID: {user_id}\nПользователь: @{username}\nMELBET ID: {xid}\nСумма: {amount}\nМетод: {method}"
                await message.answer(text)
            await message.answer("--------Выводы----------", reply_markup=main_cancel_kb())    
            for i in withdraws:
                withdraw_id = i[0]
                date = i[1]
                user_id = i[2]
                username = i[3]
                xid = i[4]
                amount = i[5]
                code = i[6]
                method = i[7]
                props = i[8]
                text = f"Зяавка № {withdraw_id}\n{date}\n\nID: {user_id}\nПользователь: @{username}\nMELBET ID: {xid}\nСумма: {amount}\nМетод: {method}\nКод: {code}\nРеквизит: {props}"
                await message.answer(text) 
        elif(message.text == "Откл/Вкл бота"):
            data = database.get_bot_data()
            status = data["status"]
            if status == "ACTIVE":
                database.update_bot_status("OFF")
                await message.answer("Бот отключен", reply_markup=main_admin_kb())
            else:
                database.update_bot_status("ACTIVE")
                await message.answer("Бот включен", reply_markup=main_admin_kb())
            state.set_state(BotState.admin)
        elif (message.text == "Разрешения"):
            data = database.get_access()
            # try:
            await message.answer("Список разрешений: ")   
            perms = []
            for col in data:
              user_id = col[0]   
              current_user = f"tg://user?id={str(user_id)}"
              await message.answer(current_user)
            #   perms.append(current_user)
            #   user_chat = await message.bot.get_chat_member(chat_id=constants.channel, user_id=user_id)
            #   if user_chat.user.username:
            #   else:
            #    await message.answer(f"tg://user?id={str(user_id)}\n{user_chat.user.full_name}")
            # except:
                # await message.answer("Список пуст")
            await state.set_state(EditBot.waiting_for_access)
            await message.answer("Выберите действие:", reply_markup=access_kb())

            
    except TypeError:
        await message.answer("Ошибка :(", reply_markup=main_admin_kb()) 
        
        
