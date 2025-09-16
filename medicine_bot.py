import os
import logging
import asyncio
from datetime import datetime, timedelta
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = "7256797517:AAH2mXF71hiIghHiV1AB8y0P-5g1W3Wxyvk"

DOCTOR_CHAT_ID = "517509056" #id врача. сейчас тут стоит мой id

user_reminders = {}
user_wellness = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    welcome_text = f"""
Привет, {user.first_name}!

Я бот-напоминалка для приема лекарств 💊

📋 Доступные команды:
/start - Начать работу
/add - Добавить напоминание
/list - Мои напоминания  
/delete - Удалить напоминание
/wellness - Отметить самочувствие
/stats - Моя статистика
/help - Помощь

💡 Ваши данные о самочувствии автоматически отправляются врачу!
    """
    await update.message.reply_text(welcome_text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
📋 Доступные команды:

/start - Начать работу с ботом
/add - Добавить новое напоминание
/list - Показать все Ваши напоминания
/delete - Удалить напоминание
/wellness - Отметить текущее самочувствие
/stats - Посмотреть статистику
/help - Показать эту справку

💊 Я помогу не забывать о приеме лекарств
❤️ Автоматически сообщу врачу о вашем самочувствии
⏰ Напоминаю каждый день в указанное время
    """
    await update.message.reply_text(help_text)


async def wellness_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для отметки самочувствия"""
    keyboard = [
        [InlineKeyboardButton("😊 Отлично", callback_data='wellness_excellent')],
        [InlineKeyboardButton("😐 Нормально", callback_data='wellness_good')],
        [InlineKeyboardButton("😕 Плохо", callback_data='wellness_bad')],
        [InlineKeyboardButton("🤒 Очень плохо", callback_data='wellness_very_bad')],
        [InlineKeyboardButton("🏥 Срочно к врачу", callback_data='wellness_emergency')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "❤️ Как вы себя чувствуете?",
        reply_markup=reply_markup
    )


async def send_to_doctor(user_id: int, wellness_data: dict, application, comment: str = None):
    """Отправка данных о самочувствии врачу"""
    try:
        if DOCTOR_CHAT_ID == "ID_ВАШЕГО_ВРАЧА_ЗДЕСЬ":
            logger.warning("ID врача не настроен")
            return

        user = await application.bot.get_chat(user_id)
        user_name = user.first_name
        if user.username:
            user_name += f" (@{user.username})"

        wellness_texts = {
            'wellness_excellent': '😊 Отлично',
            'wellness_good': '😐 Нормально',
            'wellness_bad': '😕 Плохо',
            'wellness_very_bad': '🤒 Очень плохо',
            'wellness_emergency': '🚨 СРОЧНО К ВРАЧУ'
        }

        status = wellness_texts.get(wellness_data['type'], wellness_data['type'])

        message = f"""
🚨 ДАННЫЕ О САМОЧУВСТВИИ ПАЦИЕНТА

👤 Пациент: {user_name}
🆔 ID: {user_id}
❤️ Состояние: {status}
📅 Дата: {wellness_data['date']}
⏰ Время: {wellness_data['time']}
        """

        if comment:
            message += f"💬 Комментарий: {comment}\n"

        message += f"\n📞 Связаться: tg://user?id={user_id}"

        await application.bot.send_message(
            chat_id=DOCTOR_CHAT_ID,
            text=message,
            parse_mode='HTML'
        )

        logger.info(f"Данные отправлены врачу для пользователя {user_id}")

    except Exception as e:
        logger.error(f"Ошибка отправки врачу: {e}")


async def handle_wellness_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора самочувствия"""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    wellness_type = query.data

    if user_id not in user_wellness:
        user_wellness[user_id] = []

    wellness_data = {
        'type': wellness_type,
        'timestamp': datetime.now().isoformat(),
        'date': datetime.now().strftime('%Y-%m-%d'),
        'time': datetime.now().strftime('%H:%M')
    }

    user_wellness[user_id].append(wellness_data)

    wellness_emojis = {
        'wellness_excellent': '😊',
        'wellness_good': '😐',
        'wellness_bad': '😕',
        'wellness_very_bad': '🤒',
        'wellness_emergency': '🚨'
    }

    wellness_texts = {
        'wellness_excellent': 'отлично',
        'wellness_good': 'нормально',
        'wellness_bad': 'плохо',
        'wellness_very_bad': 'очень плохо',
        'wellness_emergency': 'требуется срочная помощь'
    }

    emoji = wellness_emojis.get(wellness_type, '❤️')
    text = wellness_texts.get(wellness_type, '')

    response_text = f"""
{emoji} Записал: вы чувствуете себя {text}

📋 Данные отправлены вашему врачу.
💡 Вы можете добавить комментарий о своем состоянии.
    """

    if wellness_type == 'wellness_emergency':
        response_text += "\n🚨 Врач получил экстренное уведомление!"

    await query.edit_message_text(response_text)

    asyncio.create_task(send_to_doctor(user_id, wellness_data, context.application))

    context.user_data['state'] = 'waiting_wellness_comment'
    context.user_data['last_wellness'] = wellness_data

    keyboard = [[InlineKeyboardButton("📝 Добавить комментарий", callback_data='add_comment')],
                [InlineKeyboardButton("✅ Готово", callback_data='skip_comment')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.message.reply_text(
        "Хотите добавить комментарий для врача?",
        reply_markup=reply_markup
    )


async def handle_comment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора добавления комментария"""
    query = update.callback_query
    await query.answer()

    if query.data == 'add_comment':
        await query.edit_message_text("💬 Напишите комментарий о вашем самочувствии для врача:")
        context.user_data['state'] = 'waiting_wellness_comment'
    else:
        await query.edit_message_text("✅ Хорошо! Данные о самочувствии отправлены врачу.")
        context.user_data.clear()


async def process_wellness_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка комментария о самочувствии"""
    user_id = update.effective_user.id
    comment = update.message.text

    if user_id in user_wellness and user_wellness[user_id]:
        last_record = user_wellness[user_id][-1]
        last_record['comment'] = comment

        asyncio.create_task(send_to_doctor(user_id, last_record, context.application, comment))

        await update.message.reply_text(
            "💬 Комментарий добавлен и отправлен врачу!\n"
            "📊 Посмотреть статистику: /stats"
        )
    else:
        await update.message.reply_text("❌ Не найдена запись о самочувствии")

    context.user_data.clear()


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать статистику пользователя"""
    user_id = update.effective_user.id

    total_reminders = len(user_reminders.get(user_id, []))
    active_reminders = sum(1 for r in user_reminders.get(user_id, []) if r.get('active', True))

    wellness_data = user_wellness.get(user_id, [])
    total_wellness = len(wellness_data)

    recent_wellness = [w for w in wellness_data
                       if datetime.now() - datetime.fromisoformat(w['timestamp']) < timedelta(days=7)]

    wellness_stats = {}
    for record in recent_wellness:
        wellness_type = record['type']
        wellness_stats[wellness_type] = wellness_stats.get(wellness_type, 0) + 1

    stats_text = f"""
📊 Ваша статистика:

💊 Напоминаний: {total_reminders} (активных: {active_reminders})
❤️ Отправок самочувствия врачу: {total_wellness}

📈 Самочувствие за последнюю неделю:
"""

    wellness_names = {
        'wellness_excellent': '😊 Отлично',
        'wellness_good': '😐 Нормально',
        'wellness_bad': '😕 Плохо',
        'wellness_very_bad': '🤒 Очень плохо',
        'wellness_emergency': '🚨 Срочно'
    }

    for wellness_type, count in wellness_stats.items():
        name = wellness_names.get(wellness_type, wellness_type)
        stats_text += f"{name}: {count}\n"

    if not wellness_stats:
        stats_text += "Пока нет данных за последнюю неделю\n"

    stats_text += "\nПродолжайте отслеживать свое самочувствие! ❤️"

    await update.message.reply_text(stats_text)


async def add_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начать процесс добавления напоминания"""
    await update.message.reply_text("💊 Введите название лекарства:")
    context.user_data['state'] = 'waiting_medicine'


async def list_reminders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать все напоминания пользователя"""
    user_id = update.effective_user.id

    if user_id not in user_reminders or not user_reminders[user_id]:
        await update.message.reply_text("📝 У вас пока нет напоминаний.")
        return

    text = "📋 Ваши напоминания:\n\n"
    for i, reminder in enumerate(user_reminders[user_id], 1):
        text += f"{i}. 💊 {reminder['medicine']}\n"
        text += f"   ⏰ {reminder['time']}\n"
        text += f"   📏 {reminder['dosage']}\n"
        text += f"   🔄 {'Активно' if reminder['active'] else 'Неактивно'}\n\n"

    keyboard = [[InlineKeyboardButton("❤️ Отметить самочувствие", callback_data='wellness_from_list')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(text, reply_markup=reply_markup)


async def delete_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удалить напоминание"""
    user_id = update.effective_user.id

    if user_id not in user_reminders or not user_reminders[user_id]:
        await update.message.reply_text("❌ У вас нет напоминаний для удаления.")
        return

    keyboard = []
    for i, reminder in enumerate(user_reminders[user_id], 1):
        keyboard.append([f"{i} - {reminder['medicine']} ({reminder['time']})"])

    reply_markup = ReplyKeyboardMarkup([[KeyboardButton(text)] for text in keyboard], one_time_keyboard=True)

    await update.message.reply_text(
        "🗑️ Выберите напоминание для удаления:",
        reply_markup=reply_markup
    )
    context.user_data['state'] = 'waiting_delete'


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех сообщений"""
    user_id = update.effective_user.id
    text = update.message.text
    state = context.user_data.get('state')

    if state == 'waiting_wellness_comment':
        await process_wellness_comment(update, context)

    elif state == 'waiting_medicine':
        context.user_data['medicine'] = text
        context.user_data['state'] = 'waiting_time'
        await update.message.reply_text("⏰ Введите время напоминания (формат ЧЧ:MM, например 08:30):")

    elif state == 'waiting_time':
        try:
            time_obj = datetime.strptime(text, '%H:%M').time()
            context.user_data['time'] = text
            context.user_data['state'] = 'waiting_dosage'
            await update.message.reply_text("📏 Введите дозировку (например: 1 таблетка):")
        except ValueError:
            await update.message.reply_text("❌ Неверный формат времени! Используйте ЧЧ:MM (например: 08:30)")

    elif state == 'waiting_dosage':
        medicine = context.user_data['medicine']
        time_str = context.user_data['time']
        dosage = text

        if user_id not in user_reminders:
            user_reminders[user_id] = []

        reminder = {
            'medicine': medicine,
            'time': time_str,
            'dosage': dosage,
            'active': True
        }

        user_reminders[user_id].append(reminder)

        asyncio.create_task(schedule_reminder(user_id, reminder, context.application))

        success_text = f"""
✅ Напоминание добавлено!

💊 Лекарство: {medicine}
⏰ Время: {time_str}
📏 Дозировка: {dosage}

Я буду напоминать вам каждый день в указанное время! ⏰

❤️ После приема лекарств отмечайте самочувствие: /wellness
        """
        await update.message.reply_text(success_text)

        context.user_data.clear()

    elif state == 'waiting_delete':
        try:
            choice = int(text.split(' - ')[0]) - 1
            if 0 <= choice < len(user_reminders[user_id]):
                removed = user_reminders[user_id].pop(choice)
                removed['active'] = False
                await update.message.reply_text(
                    f"✅ Напоминание для '{removed['medicine']}' удалено.",
                    reply_markup=None
                )
                context.user_data.clear()
            else:
                await update.message.reply_text("❌ Неверный выбор.", reply_markup=None)
        except (ValueError, IndexError):
            await update.message.reply_text("❌ Неверный формат. Попробуйте снова.", reply_markup=None)

    else:
        await update.message.reply_text("🤔 Не понимаю команду. Используйте /help для справки.")


async def schedule_reminder(user_id: int, reminder: dict, application):
    """Запуск напоминания в фоне"""
    while reminder.get('active', True):
        try:
            now = datetime.now()
            target_time = datetime.strptime(reminder['time'], '%H:%M').time()

            target_datetime = datetime.combine(now.date(), target_time)
            if now.time() > target_time:
                target_datetime += timedelta(days=1)

            wait_seconds = (target_datetime - now).total_seconds()

            if wait_seconds > 0:
                await asyncio.sleep(wait_seconds)

                if reminder.get('active', True):
                    reminder_text = f"""
🔔 ВРЕМЯ ПРИНЯТЬ ЛЕКАРСТВО!

💊 Лекарство: {reminder['medicine']}
📏 Дозировка: {reminder['dosage']}
⏰ Время: {datetime.now().strftime('%H:%M')}

Не забудьте принять лекарство вовремя! ✅

❤️ После приема отметьте самочувствие: /wellness
                    """
                    await application.bot.send_message(chat_id=user_id, text=reminder_text)

                    await asyncio.sleep(60)

            await asyncio.sleep(60)

        except Exception as e:
            logger.error(f"Ошибка в напоминании: {e}")
            await asyncio.sleep(300)


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}")
    if update and update.effective_message:
        await update.effective_message.reply_text("❌ Произошла ошибка. Попробуйте снова.")


def main():
    """Основная функция"""
    if BOT_TOKEN == "idбота":
        print("❌ Вставьте ваш настоящий токен бота в переменную BOT_TOKEN!")
        return

    if DOCTOR_CHAT_ID == "idврача": #id врача в 16 строке. чтобы уведомления о самочувствии пациента приходили вам, вставьте туда свой id
        print("⚠️  Предупреждение: ID врача не настроен!")
        print("Данные о самочувствии не будут отправляться врачу")

    application = Application.builder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("add", add_reminder))
    application.add_handler(CommandHandler("list", list_reminders))
    application.add_handler(CommandHandler("delete", delete_reminder))
    application.add_handler(CommandHandler("wellness", wellness_command))
    application.add_handler(CommandHandler("stats", stats_command))

    application.add_handler(CallbackQueryHandler(handle_wellness_callback))
    application.add_handler(CallbackQueryHandler(handle_comment_callback))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    application.add_error_handler(error_handler)

    print("🤖 Бот запущен...")
    print("📞 Перейдите в Telegram и напишите /start вашему боту")
    print("❤️ Данные о самочувствии отправляются врачу!")
    print("⚠️  Не забудьте настроить ID врача в переменной DOCTOR_CHAT_ID")
    application.run_polling()


if __name__ == '__main__':
    main()