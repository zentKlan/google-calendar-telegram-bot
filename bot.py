import os, asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv
load_dotenv()
token = os.environ["BOT_TOKEN"]
dp = Dispatcher()

@dp.message(Command("start"))
async def start(message: Message):
    await message.answer("Blow me")

@dp.message(Command("ping"))
async def ping(message: Message, bot: Bot):
    await bot.send_message(chat_id=message.chat.id, text="hong")

@dp.message(Command("slots"))
async def slots(message: Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="09:00", callback_data="slot:09:00"),
        InlineKeyboardButton(text="09:45", callback_data="slot:09:45")],
    ])    
    await message.answer("Pick the time:", reply_markup=keyboard)

# button pressing
@dp.callback_query(F.data.startswith("slot:"))
async def chosen(callback: CallbackQuery):
    time = callback.data.removeprefix("slot:")
    await callback.message.answer(f"You chose {time}")
    await callback.answer()   # removes "clocks" on button


@dp.message(F.text)
async def other(message: Message):
    await message.answer("only /start, /ping & /slots")

async def main():
    bot = Bot(token)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())