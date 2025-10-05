import sqlite3
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

# ===== CONFIG =====
TOKEN = "8414308442:AAEN1S4P1_oB6aK7up-QRDi0VIPok_iBRH0"
OFFICER_PASSWORD = "roffflll812"

# ===== LOGGING =====
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ===== DATABASE =====
def init_db():
    conn = sqlite3.connect("players.db", check_same_thread=False)
    cursor = conn.cursor()
    
    # Создаем таблицы, если они не существуют
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS players(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_nick TEXT,
        tg_username TEXT,
        report_status TEXT DEFAULT 'notdone',
        report_file_id TEXT
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS officers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tg_username TEXT UNIQUE
    )
    """)
    conn.commit()
    logger.info("База данных подключена")
    return conn, cursor

conn, cursor = init_db()

def get_player(tg_username):
    cursor.execute("SELECT * FROM players WHERE tg_username=?", (tg_username,))
    return cursor.fetchone()

def add_or_update_nick(tg_username, game_nick):
    if get_player(tg_username):
        cursor.execute("UPDATE players SET game_nick=? WHERE tg_username=?", (game_nick, tg_username))
    else:
        cursor.execute("INSERT INTO players (tg_username, game_nick) VALUES (?,?)", (tg_username, game_nick))
    conn.commit()

def delete_player(tg_username):
    cursor.execute("DELETE FROM players WHERE tg_username=?", (tg_username,))
    conn.commit()

def is_officer(tg_username):
    cursor.execute("SELECT * FROM officers WHERE tg_username=?", (tg_username,))
    return cursor.fetchone() is not None

def add_officer(tg_username):
    try:
        cursor.execute("INSERT OR IGNORE INTO officers (tg_username) VALUES (?)", (tg_username,))
        conn.commit()
    except:
        pass

def get_all_officers():
    cursor.execute("SELECT tg_username FROM officers")
    return [row[0] for row in cursor.fetchall()]

def clear_all_reports():
    cursor.execute("UPDATE players SET report_status='notdone' WHERE report_status='approved' OR report_status='done'")
    conn.commit()

# ===== FSM STATES =====
class States(StatesGroup):
    registration = State()
    awaiting_confirmation_report = State()
    awaiting_report_file = State()
    officer_password = State()
    officer_menu = State()
    delete_player = State()
    officer_approve = State()
    officer_comment = State()
    change_nick = State()
    clear_reports_confirm = State()

# ===== KEYBOARDS =====
def main_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Регистрация✍️")],
            [KeyboardButton(text="Отправить отчёт📑"), KeyboardButton(text="Изменить ник✍️")],
            [KeyboardButton(text="Офицерская система👮")]
        ],
        resize_keyboard=True
    )

def back_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Назад🔙")]], resize_keyboard=True)

def yes_no_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Да"), KeyboardButton(text="Нет")]], resize_keyboard=True)

def officer_menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Проверить отчёты📑")],
            [KeyboardButton(text="Все игроки👩‍👩‍👦‍👦"), KeyboardButton(text="Не сдавшие отчёт🤨")],
            [KeyboardButton(text="Удалить игрока🚫"), KeyboardButton(text="Очистить отчёты🆑")],
            [KeyboardButton(text="Выход из системы🔚")]
        ],
        resize_keyboard=True
    )

def approve_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Одобрено✅"), KeyboardButton(text="Отклонено❌")],
            [KeyboardButton(text="Назад🔙")]
        ],
        resize_keyboard=True
    )

def clear_reports_confirm_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Да, я уверен")],
            [KeyboardButton(text="Назад🔙")]
        ],
        resize_keyboard=True
    )

# ===== BASIC HANDLERS =====
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer("Привет! Это бот для отправки отчётности! Выбери действие...", reply_markup=main_menu_kb())

@dp.message(lambda message: message.text == "Назад🔙")
async def back_handler(message: types.Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state in [States.officer_menu, States.officer_approve, States.officer_comment, States.delete_player, States.clear_reports_confirm]:
        await message.answer("Офицерское меню:", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)
    else:
        await message.answer("Главное меню:", reply_markup=main_menu_kb())
        await state.clear()

# ===== REGISTRATION =====
@dp.message(lambda message: message.text == "Регистрация✍️")
async def registration_start(message: types.Message, state: FSMContext):
    player = get_player(message.from_user.username)
    if player:
        await message.answer(f"Вы уже зарегистрированы! Ваш ник: {player[1]}", reply_markup=main_menu_kb())
        return
    await message.answer("Введите ваш внутриигровой никнейм для регистрации:", reply_markup=back_kb())
    await state.set_state(States.registration)

@dp.message(States.registration)
async def registration_complete(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Главное меню:", reply_markup=main_menu_kb())
        await state.clear()
        return
    add_or_update_nick(message.from_user.username, message.text)
    await message.answer(f"Регистрация завершена! Ваш ник: {message.text}", reply_markup=main_menu_kb())
    await state.clear()

# ===== CHANGE NICK =====
@dp.message(lambda message: message.text == "Изменить ник✍️")
async def change_nick_start(message: types.Message, state: FSMContext):
    await message.answer("Введите новый внутриигровой никнейм:", reply_markup=back_kb())
    await state.set_state(States.change_nick)

@dp.message(States.change_nick)
async def change_nick_complete(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Главное меню:", reply_markup=main_menu_kb())
        await state.clear()
        return
    add_or_update_nick(message.from_user.username, message.text)
    await message.answer(f"Никнейм изменён! Ваш новый ник: {message.text}", reply_markup=main_menu_kb())
    await state.clear()

# ===== REPORT SYSTEM =====
@dp.message(lambda message: message.text == "Отправить отчёт📑")
async def send_report(message: types.Message, state: FSMContext):
    player = get_player(message.from_user.username)
    if not player or not player[1]:
        await message.answer("Сначала зарегистрируйтесь через кнопку 'Регистрация✍️'!", reply_markup=main_menu_kb())
        return
    await message.answer(f"Ваш никнейм {player[1]}?", reply_markup=yes_no_kb())
    await state.set_state(States.awaiting_confirmation_report)
    await state.update_data(game_nick=player[1])

@dp.message(States.awaiting_confirmation_report)
async def confirm_report_nick(message: types.Message, state: FSMContext):
    if message.text == "Да":
        await message.answer("Отправьте скриншот отчёта", reply_markup=back_kb())
        await state.set_state(States.awaiting_report_file)
    elif message.text == "Нет":
        await message.answer("Пожалуйста, обновите ваш ник через кнопку 'Изменить ник✍️'", reply_markup=main_menu_kb())
        await state.clear()

# ОБРАБОТЧИК ФАЙЛОВ ОТЧЕТА
@dp.message(States.awaiting_report_file)
async def handle_report_file(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Главное меню:", reply_markup=main_menu_kb())
        await state.clear()
        return
    
    logger.info(f"Received message in awaiting_report_file: {message.content_type}")
    
    if message.photo:
        file_id = message.photo[-1].file_id
        await process_report_file(message, file_id, state)
    elif message.document:
        file_id = message.document.file_id
        await process_report_file(message, file_id, state)
    else:
        await message.answer("❌ Пожалуйста, отправьте скриншот или файл отчёта.", reply_markup=back_kb())

async def process_report_file(message: types.Message, file_id: str, state: FSMContext):
    data = await state.get_data()
    game_nick = data.get("game_nick")
    
    if game_nick:
        add_or_update_nick(message.from_user.username, game_nick)
        cursor.execute("UPDATE players SET report_status='done', report_file_id=? WHERE tg_username=?", 
                      (file_id, message.from_user.username))
        conn.commit()
        
        # Уведомление всех офицеров о новом отчете
        officers = get_all_officers()
        for officer_username in officers:
            try:
                await bot.send_message(
                    officer_username,
                    f"📑 Поступил новый отчёт от игрока {game_nick} (@{message.from_user.username})"
                )
            except Exception as e:
                logger.error(f"Не удалось отправить уведомление офицеру {officer_username}: {e}")
        
    await message.answer("✅ Отчёт отправлен! Ожидайте проверки!", reply_markup=main_menu_kb())
    await state.clear()

# ===== OFFICER SYSTEM =====
@dp.message(lambda message: message.text == "Офицерская система👮")
async def officer_system(message: types.Message, state: FSMContext):
    if is_officer(message.from_user.username):
        await message.answer(f"Приветствую, офицер {message.from_user.username}👮!", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)
        return
        
    await message.answer("Введите пароль офицера:", reply_markup=back_kb())
    await state.set_state(States.officer_password)

@dp.message(States.officer_password)
async def check_officer_password(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Главное меню:", reply_markup=main_menu_kb())
        await state.clear()
        return
        
    if message.text == OFFICER_PASSWORD:
        add_officer(message.from_user.username)
        await message.answer(f"Приветствую, офицер {message.from_user.username}👮!", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)
    else:
        await message.answer("❌ Пароль неверный!", reply_markup=main_menu_kb())
        await state.clear()

@dp.message(States.officer_menu)
async def officer_buttons(message: types.Message, state: FSMContext):
    text = message.text
    if text == "Выход из системы🔚":
        await message.answer("Вы вышли из офицерской системы.", reply_markup=main_menu_kb())
        await state.clear()
    elif text == "Все игроки👩‍👩‍👦‍👦":
        cursor.execute("SELECT game_nick, tg_username, report_status FROM players")
        players = cursor.fetchall()
        if players:
            msg_lines = [f"Всего игроков: {len(players)}"]
            for i, p in enumerate(players, 1):
                status = "✅" if p[2] == 'approved' else '❌'
                officer_emoji = "👮" if is_officer(p[1]) else ""
                msg_lines.append(f"{i}. {status} | {p[0]}{officer_emoji} | @{p[1]}")
            msg = "\n".join(msg_lines)
        else:
            msg = "Нет игроков."
        await message.answer(msg, reply_markup=officer_menu_kb())
    elif text == "Не сдавшие отчёт🤨":
        cursor.execute("SELECT game_nick, tg_username FROM players WHERE report_status != 'approved' OR report_status IS NULL")
        players = cursor.fetchall()
        if players:
            msg_lines = [f"Не сдали отчёт: {len(players)}"]
            for i, p in enumerate(players, 1):
                officer_emoji = "👮" if is_officer(p[1]) else ""
                msg_lines.append(f"{i}. ❌ | {p[0]}{officer_emoji} | @{p[1]}")
            msg = "\n".join(msg_lines)
        else:
            msg = "Все сдали отчёт."
        await message.answer(msg, reply_markup=officer_menu_kb())
    elif text == "Удалить игрока🚫":
        await message.answer("Введите @tgtag игрока для удаления:", reply_markup=back_kb())
        await state.set_state(States.delete_player)
    elif text == "Очистить отчёты🆑":
        await message.answer("Вы уверены, что хотите очистить отчёты?", reply_markup=clear_reports_confirm_kb())
        await state.set_state(States.clear_reports_confirm)
    elif text == "Проверить отчёты📑":
        cursor.execute("SELECT tg_username, game_nick, report_file_id FROM players WHERE report_status='done' LIMIT 1")
        entry = cursor.fetchone()
        
        if not entry:
            await message.answer("Нет новых отчётов для проверки.", reply_markup=officer_menu_kb())
            return

        tg_username, game_nick, report_file_id = entry
        
        await state.update_data(current_player=tg_username)
        
        status_text = f"Игрок: {game_nick} (@{tg_username})\n📑: Ожидает проверки"
        
        if report_file_id:
            try:
                await message.answer_photo(report_file_id, caption=status_text, reply_markup=approve_kb())
            except:
                await message.answer(status_text + "\n\nНе удалось загрузить скриншот отчёта", reply_markup=approve_kb())
        else:
            await message.answer(status_text, reply_markup=approve_kb())
        
        await state.set_state(States.officer_approve)

@dp.message(States.delete_player)
async def delete_player_handler(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Офицерское меню:", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)
        return
        
    tg = message.text.replace("@", "").strip()
    if tg:
        delete_player(tg)
        await message.answer(f"Игрок @{tg} удалён.", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)

@dp.message(States.clear_reports_confirm)
async def clear_reports_handler(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Офицерское меню:", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)
        return
        
    if message.text == "Да, я уверен":
        clear_all_reports()
        await message.answer("✅ Все отчёты очищены!", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)

@dp.message(States.officer_approve)
async def approve_decline(message: types.Message, state: FSMContext):
    if message.text == "Назад🔙":
        await message.answer("Офицерское меню:", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)
        return
        
    if message.text in ["Одобрено✅", "Отклонено❌"]:
        data = await state.get_data()
        tg = data.get("current_player")
        decision = message.text
        
        if "Одобрено" in message.text:
            new_status = 'approved'
            decision_text = "одобрен"
        else:
            new_status = 'rejected'
            decision_text = "отклонён"
            
        cursor.execute("UPDATE players SET report_status=? WHERE tg_username=?", (new_status, tg))
        conn.commit()
        
        # Уведомление игрока о результате проверки
        try:
            player = get_player(tg)
            if player:
                await bot.send_message(
                    tg,
                    f"Ваш отчёт {decision_text} офицером {message.from_user.username}👮"
                )
        except Exception as e:
            logger.error(f"Не удалось отправить уведомление игроку {tg}: {e}")
        
        await message.answer(f"Отчёт {decision_text.lower()}!", reply_markup=officer_menu_kb())
        await state.set_state(States.officer_menu)

# ===== RUN BOT =====
if __name__ == "__main__":
    import asyncio
    import os
    print("Бот запущен на хостинге!")
    asyncio.run(dp.start_polling(bot, skip_updates=True))