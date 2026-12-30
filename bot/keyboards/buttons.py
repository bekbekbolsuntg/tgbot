from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from constants import channel_link, owner, is_owner, is_staff



def main_kb(user_id):
    kb_list = [
        [KeyboardButton(text="Пополнение", icon_custom_emoji_id="5361841922560266597", style="success"), KeyboardButton(text="Вывод",icon_custom_emoji_id="5310191758255099001", style="danger")],
        [(KeyboardButton(text="👤 Личный кабинет", style="primary"))]
        
    ]
    if is_staff(user_id):
        kb_list.append([KeyboardButton(text="⚙️ Настройки")])
    keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True, input_field_placeholder="Что вы хотите сделать:")
    return keyboard

def main_cancel_kb():
    keyboard = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Отменить")]], resize_keyboard=True, one_time_keyboard=True)
    return keyboard

def main_id_kb(xid):
    kb_list = [
        [KeyboardButton(text=str(xid))],
        [KeyboardButton(text="Отменить")]
    ]
    
    keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True)
    return keyboard

def main_sums_kb():
    kb_list = [
        [KeyboardButton(text=str(500)), KeyboardButton(text=str(1000)), KeyboardButton(text=str(2000))],
        [KeyboardButton(text=str(5000)), KeyboardButton(text=str(10000)), KeyboardButton(text=str(50000))],
        [KeyboardButton(text="Отменить")]
    ]
    
    keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True)
    return keyboard

# def main_contest_kb(user_id, isContest, isParticipants):
#     kb_list = [
#         [KeyboardButton(text="Отменить")]
#     ]
#     if user_id == owner and not isContest:
#      kb_list.insert(0, [KeyboardButton(text="Объявить розыгрыш")])
    
#     if isContest and user_id == owner:
#         kb_list.insert(0, [KeyboardButton(text="Опубликовать на канал")])
#         kb_list.insert(1, [KeyboardButton(text="Удалить розыгрыш")])
    
#     if isContest and user_id == owner and isParticipants:
#         kb_list.insert(1, [KeyboardButton(text="Объявить победителя")])
#         # kb_list.insert(2, [KeyboardButton(text="Объявить победителя (Честно)")])  
    
#     keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True)
#     return keyboard

# def join_contest_url_kb():
#     builder = InlineKeyboardBuilder()
#     builder.row(
#         InlineKeyboardButton(text="Участвовать", url="https://t.me/"),
#     )
#     keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
#     return keyboard

# def join_contest_kb():
#     builder = InlineKeyboardBuilder()
#     builder.row(
#         InlineKeyboardButton(text="Участвовать", callback_data="participate"),
#     )
#     keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
#     return keyboard

def _reply_kb(rows, placeholder=None):
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=text) for text in row] for row in rows],
        resize_keyboard=True, one_time_keyboard=True, input_field_placeholder=placeholder,
    )

def main_admin_kb(user_id):
    rows = []
    if is_owner(user_id):
        rows += [
            ["Редактировать службу поддержки"],
            ["Редактировать реквизиты"],
            ["Добавить реквизит", "📷 Добавить QR"],
            ["💰 Лимиты", "👥 Админы"],
            ["🎮 Сервисы", "🏦 Баланс кассы"],
            ["Откл/Вкл бота"],
        ]
    rows += [
        ["История", "👤 История пользователя"],
        ["⏳ Ожидающие заявки"],
        ["📢 Рассылка", "📊 Статистика"],
        ["Отменить"],
    ]
    return _reply_kb(rows, "Что вы хотите сделать?")

def limits_kb():
    return _reply_kb([["Мин. пополнение", "Макс. пополнение"], ["Мин. вывод"], ["Отменить"]])

def admins_kb():
    return _reply_kb([["Назначить админа", "Снять админа"], ["Отменить"]])

def qr_done_kb():
    return _reply_kb([["✅ Готово"], ["Отменить"]])

def qr_edit_kb():
    return _reply_kb([["Заменить фото", "Изменить кнопки"], ["Удалить"], ["Отменить"]])

def services_kb(services):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=name, icon_custom_emoji_id=f"{5379739107117249396 if service_id == 1 else 5296381187835594597 if service_id == 2 else 5257969358277222885}", callback_data=f"service:{service_id}")]
        for service_id, name, _ in services
    ])

def services_admin_kb():
    return _reply_kb([["Добавить сервис", "Удалить сервис"], ["Инструкция вывода"], ["Отменить"]])

def services_choice_kb(services):
    return _reply_kb([[name] for _, name, _ in services] + [["Отменить"]])

def pay_links_kb(links):
    if not links:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=title, url=url)] for title, url in links])

def access_kb():
    kb_list = [
        [KeyboardButton(text="Дать доступ")],
        [KeyboardButton(text="Убрать доступ")],
        [KeyboardButton(text="Отменить")]
    ]
    keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True, input_field_placeholder="Что вы хотите сделать?")
    return keyboard

def main_admin_props_kb(data):
    kb_list = []
    for col in data:
        name = col[1]
        props = col[2]
        kb_list.append([KeyboardButton(text=name + f" {props}")])
    kb_list.append([KeyboardButton(text="Отменить")])
    keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True)
    return keyboard

def main_admin_props_edit_kb():
    kb_list = [
        [KeyboardButton(text="Удалить")],
        [KeyboardButton(text="Отменить")]
    ]
    keyboard = ReplyKeyboardMarkup(keyboard=kb_list, resize_keyboard=True, one_time_keyboard=True)
    return keyboard
    



def main_inline_replenish_kb(data):
    builder = InlineKeyboardBuilder()
    for col in data:
        builder.row(InlineKeyboardButton(text=col[1], callback_data=col[1]))
    # builder.row(
    #     InlineKeyboardButton(text="По номеру телефона", callback_data="replenish1")  
    # )
   # builder.row(
   #     InlineKeyboardButton(text="С помощью QR", callback_data="replenish2")  
   # )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard

def main_inline_withdraw_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="QR (Любой банк)", callback_data="withdraw1"),
    #    InlineKeyboardButton(text="О! Деньги", callback_data="withdraw2")
    )
    #builder.row(
    #    InlineKeyboardButton(text="По номеру карты", callback_data="withdraw3"),
    #    InlineKeyboardButton(text="Optima Bank", callback_data="withdraw4")
    #)
    #builder.row(
    #    InlineKeyboardButton(text="Kompanion Bank", callback_data="withdraw5"),
    #    InlineKeyboardButton(text="BakAi Bank", callback_data="withdraw6")
    #)
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard


def main_inline_admin_replenish_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Одобрить", callback_data="accept"),
        InlineKeyboardButton(text="Отклонить", callback_data="cancel"),
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard

def main_inline_admin_withdraw_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Одобрить", callback_data="waccept"),
        InlineKeyboardButton(text="Отклонить", callback_data="wcancel"),
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard


def subscribe_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Подписаться", url=channel_link),
        InlineKeyboardButton(text="Проверить", callback_data="subscribe"),
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard

def payment_kb(url):
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Оплатить", url=url or channel_link),
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard

def block_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Заблокировать", callback_data="block_user"),
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard

def unblock_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Разблокировать", callback_data="unblock_user"),
    )
    keyboard = InlineKeyboardMarkup(inline_keyboard=builder.export())
    return keyboard


def broadcast_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Запустить бота", callback_data="start_bot", style="success")]
    ])


def broadcast_confirm_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="✅ Отправить")], [KeyboardButton(text="Отменить")]],
        resize_keyboard=True,
    )
