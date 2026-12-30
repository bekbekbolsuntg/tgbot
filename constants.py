from bot.database import database


bot_admin = database.get_bot_data()["admin"] or "none"


channel = "-1003789399821"
channel_link = "https://t.me/jumpayx"

# int, чтобы сравнение с message.chat.id работало
replenish_chat_id = -5150143310
withdraw_chat_id = -5150143310
second_chat_id = -5488108920

owner = 7492302415
owner2 = 8719622646
owner3 = 7538254915
owners = (owner, owner2, owner3)


def is_owner(user_id) -> bool:
    return user_id in owners


def is_staff(user_id) -> bool:
    """Владелец или назначенный админ."""
    return is_owner(user_id) or database.is_admin(user_id)
