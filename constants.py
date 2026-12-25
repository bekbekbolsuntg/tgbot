from bot.database import database


bot_admin = database.get_bot_data()["admin"] or "none"


channel = "-1003789399821"
channel_link = "https://t.me/jumpayx"

# int, чтобы сравнение с message.chat.id работало
replenish_chat_id = -5150143310
withdraw_chat_id = -5150143310


owner = 7492302415
owner2 = 8719622646
owner3 = 7538254915
owners = (owner, owner2, owner3)
