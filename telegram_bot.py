import os
import json
import asyncio
import re
from typing import Dict, List, Optional
import logging
from datetime import datetime, timedelta

from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode

load_dotenv()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class StudyBot:
    def __init__(self, token: str):
        self.token = token
        self.application = Application.builder().token(token).build()
        self.user_data_file = "user_data.json"
        self.theory_folder = "теория"
        self.images_folder = "images"

        self.lecture_files = self._create_lecture_mapping()

        self.group_schedule = {
            "1": {"lecture": "среда", "seminar": "среда"},
            "2": {"lecture": "среда", "seminar": "вторник"},
            "3": {"lecture": "среда", "seminar": "вторник"},
            "4": {"lecture": "среда", "seminar": "среда"},
            "5": {"lecture": "среда", "seminar": "понедельник"},
            "6": {"lecture": "среда", "seminar": "понедельник"},
            "7": {"lecture": "среда", "seminar": "понедельник"}
        }

        self.user_data = self.load_user_data()
        self.setup_handlers()

    def _create_lecture_mapping(self) -> Dict[int, str]:
        lecture_mapping = {}

        if not os.path.exists(self.theory_folder):
            logger.warning(f"Папка {self.theory_folder} не найдена")
            return lecture_mapping

        files = os.listdir(self.theory_folder)
        logger.info(f"Найдены файлы в папке теории: {files}")

        for file in files:
            if file.endswith('.pdf'):
                match = re.search(r'Lec-(\d+)', file)
                if match:
                    lecture_num = int(match.group(1))
                    lecture_mapping[lecture_num] = file
                    logger.info(f"Добавлена лекция {lecture_num}: {file}")

        logger.info(f"Создан маппинг лекций: {lecture_mapping}")
        return lecture_mapping

    def load_user_data(self) -> Dict:
        if os.path.exists(self.user_data_file):
            try:
                with open(self.user_data_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Ошибка загрузки данных пользователей: {e}")
        return {}

    def save_user_data(self):
        try:
            with open(self.user_data_file, 'w', encoding='utf-8') as f:
                json.dump(self.user_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Ошибка сохранения данных пользователей: {e}")

    def setup_handlers(self):
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("lecture", self.lecture_command))
        self.application.add_handler(CommandHandler("lectures", self.lectures_command))
        self.application.add_handler(CommandHandler("mygroup", self.mygroup_command))
        self.application.add_handler(CallbackQueryHandler(self.button_callback))

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = str(update.effective_user.id)

        if user_id not in self.user_data:
            self.user_data[user_id] = {
                "group": None,
                "lecture_reminders": {},
                "last_lecture_date": None
            }
            self.save_user_data()

        keyboard = [
            [InlineKeyboardButton("Группа 1", callback_data="group_1")],
            [InlineKeyboardButton("Группа 2", callback_data="group_2")],
            [InlineKeyboardButton("Группа 3", callback_data="group_3")],
            [InlineKeyboardButton("Группа 4", callback_data="group_4")],
            [InlineKeyboardButton("Группа 5", callback_data="group_5")],
            [InlineKeyboardButton("Группа 6", callback_data="group_6")],
            [InlineKeyboardButton("Группа 7", callback_data="group_7")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "👋 Добро пожаловать в бота для повторения теории по математическому анализу!\n\n"
            "📚 Что умеет этот бот:\n"
            "• Отправляет PDF лекции по вашему запросу\n"
            "• Помогает организовать повторение материала\n"
            "Выберите вашу группу:",
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )

    async def send_memory_theory(self, update: Update):
        try:
            memory_text = """
    🧠 <b>Научный подход к запоминанию</b>

    Кривая забывания Германа Эббингауза показывает, как мы теряем информацию со временем:

    <b>Без повторения:</b>
    • Через 1 час забывается ~50% информации
    • Через 1 день забывается ~70%  
    • Через 1 неделю забывается ~90%

    <b>С грамотным повторением:</b>
    • Первое повторение: через 1 день
    • Второе повторение: через 2-3 дня
    • Третье повторение: через неделю
    • Дальнейшие повторения: с увеличивающимися интервалами

    ✅ <b>Результат:</b> Информация переходит в долговременную память!
            """

            await update.message.reply_text(memory_text, parse_mode=ParseMode.HTML)

            image_path = os.path.join(self.images_folder, "forgetting_curve.jpg")

            if os.path.exists(image_path):
                try:
                    with open(image_path, 'rb') as photo:
                        await update.message.reply_photo(
                            photo=photo,
                            caption="📊 <b>Кривая забывания Эббингауза</b>\n\nГрафик показывает эффективность повторений в разные промежутки времени",
                            parse_mode=ParseMode.HTML
                        )
                    logger.info("✅ Изображение успешно отправлено!")
                except Exception as photo_error:
                    logger.error(f"❌ Ошибка при отправке изображения: {photo_error}")
                    await self.try_alternative_image_formats(update, image_path)
            else:
                await update.message.reply_text(
                    "📊 <b>Кривая забывания</b>\n\n"
                    "Представьте график, где по вертикали - % запомненной информации, "
                    "по горизонтали - время. Без повторения кривая резко падает вниз. "
                    "С повторениями - остается на высоком уровне!",
                    parse_mode=ParseMode.HTML
                )

            # Объясняем как работает бот
            bot_explanation = """
    🎯 <b>Как этот бот поможет вам:</b>

    Этот бот использует принципы интервального повторения:

    1. <b>Вечером в день лекции</b> - первое повторение (закрепление)
    2. <b>Через 2 дня после лекции</b> - второе повторение (углубление)  
    3. <b>За 2 дня до семинара</b> - третье повторение (подготовка)

    Такой подход поможет вам запомнить теорию математического анализа на долгое время! 🚀
            """

            await update.message.reply_text(bot_explanation, parse_mode=ParseMode.HTML)

        except Exception as e:
            logger.error(f"Ошибка при отправке теории запоминания: {e}")
            await update.message.reply_text(
                "🧠 <b>Научный подход к запоминанию</b>\n\n"
                "Исследования показывают: грамотное повторение в правильные моменты "
                "помогает запомнить информацию в 3-5 раз эффективнее!\n\n"
                "Этот бот напомнит вам повторить теорию в оптимальные сроки для лучшего запоминания.",
                parse_mode=ParseMode.HTML
            )

    async def try_alternative_image_formats(self, update: Update, base_path: str):
        alternative_extensions = ['.jpeg', '.png', '.gif', '.bmp']
        base_name = os.path.splitext(base_path)[0]

        for ext in alternative_extensions:
            alt_path = base_name + ext
            if os.path.exists(alt_path):
                try:
                    logger.info(f"Пробуем альтернативный формат: {alt_path}")
                    with open(alt_path, 'rb') as photo:
                        await update.message.reply_photo(
                            photo=photo,
                            caption="📊 <b>Кривая забывания Эббингауза</b>",
                            parse_mode=ParseMode.HTML
                        )
                    logger.info(f"✅ Успешно отправлено изображение {alt_path}")
                    return
                except Exception as e:
                    logger.error(f"Ошибка с альтернативным форматом {ext}: {e}")

    async def memory_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await self.send_memory_theory(update)

    def setup_handlers(self):
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("lecture", self.lecture_command))
        self.application.add_handler(CommandHandler("lectures", self.lectures_command))
        self.application.add_handler(CommandHandler("mygroup", self.mygroup_command))
        self.application.add_handler(CommandHandler("memory", self.memory_command))  # Новая команда
        self.application.add_handler(CallbackQueryHandler(self.button_callback))

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = str(update.effective_user.id)

        if user_id not in self.user_data:
            self.user_data[user_id] = {
                "group": None,
                "lecture_reminders": {},
                "last_lecture_date": None
            }
            self.save_user_data()

        await self.send_memory_theory(update)

        keyboard = [
            [InlineKeyboardButton("Группа 1", callback_data="group_1")],
            [InlineKeyboardButton("Группа 2", callback_data="group_2")],
            [InlineKeyboardButton("Группа 3", callback_data="group_3")],
            [InlineKeyboardButton("Группа 4", callback_data="group_4")],
            [InlineKeyboardButton("Группа 5", callback_data="group_5")],
            [InlineKeyboardButton("Группа 6", callback_data="group_6")],
            [InlineKeyboardButton("Группа 7", callback_data="group_7")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            "👋 Добро пожаловать в бота для повторения теории по математическому анализу!\n\n"
            "📚 <b>Что умеет этот бот:</b>\n"
            "• Автоматически напоминает о повторении теории\n"
            "• Отправляет PDF лекции по вашему запросу\n"
            "• Помогает запоминать информацию надолго\n"
            "• Учитывает расписание вашей группы\n\n"
            "Выберите вашу группу:",
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        help_text = """
📚 Команды бота:

/start - Начать работу с ботом
/help - Показать это сообщение  
/lecture [номер] - Получить лекцию по номеру
/lectures - Показать список всех доступных лекций
/mygroup - Показать вашу группу

Расписание групп:
• Группы 1, 4: лекция и семинар в среду
• Группы 2, 3: лекция в среду, семинар во вторник
• Группы 5, 6, 7: лекция в среду, семинар в понедельник
        """
        await update.message.reply_text(help_text, parse_mode=ParseMode.HTML)

    async def lecture_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args:
            available_lectures = sorted(self.lecture_files.keys())
            if available_lectures:
                lectures_list = "\n".join([f"• Лекция {num}" for num in available_lectures])
                await update.message.reply_text(
                    f"📚 Доступные лекции:\n\n{lectures_list}\n\n"
                    f"Использование: /lecture [номер]\nПример: /lecture 1",
                    parse_mode=ParseMode.HTML
                )
            else:
                await update.message.reply_text(
                    "Лекции не найдены. Использование: /lecture [номер]\nПример: /lecture 1"
                )
            return

        try:
            lecture_num = int(context.args[0])

            if lecture_num not in self.lecture_files:
                available_lectures = sorted(self.lecture_files.keys())
                if available_lectures:
                    lectures_list = ", ".join(map(str, available_lectures))
                    await update.message.reply_text(
                        f"Лекция {lecture_num} не найдена.\n\n"
                        f"Доступные лекции: {lectures_list}"
                    )
                else:
                    await update.message.reply_text(f"Лекция {lecture_num} не найдена")
                return

            file_path = os.path.join(self.theory_folder, self.lecture_files[lecture_num])

            if os.path.exists(file_path):
                with open(file_path, 'rb') as file:
                    await update.message.reply_document(
                        document=file,
                        filename=f"Лекция_{lecture_num}.pdf",
                        caption=f"📖 Лекция {lecture_num}",
                        parse_mode=ParseMode.HTML
                    )
                logger.info(f"Отправлена лекция {lecture_num} пользователю {update.effective_user.id}")
            else:
                await update.message.reply_text(f"Файл лекции {lecture_num} не найден")

        except ValueError:
            await update.message.reply_text("Номер лекции должен быть числом")
        except Exception as e:
            logger.error(f"Ошибка при отправке лекции {lecture_num}: {e}")
            await update.message.reply_text("Произошла ошибка при отправке лекции")

    async def lectures_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self.lecture_files:
            await update.message.reply_text("📚 Лекции не найдены")
            return

        available_lectures = sorted(self.lecture_files.keys())
        lectures_list = "\n".join([f"• Лекция {num}" for num in available_lectures])

        message = f"📚 Доступные лекции ({len(available_lectures)}):</b>\n\n{lectures_list}\n\n"
        message += f"Для получения лекции используйте: /lecture [номер]\n"
        message += f"Пример: /lecture 1"

        await update.message.reply_text(message, parse_mode=ParseMode.HTML)

    async def mygroup_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = str(update.effective_user.id)
        if user_id in self.user_data and self.user_data[user_id]["group"]:
            group = self.user_data[user_id]["group"]
            schedule = self.group_schedule[group]
            await update.message.reply_text(
                f"Ваша группа: {group}\n"
                f"Лекция: {schedule['lecture']}\n"
                f"Семинар: {schedule['seminar']}"
            )
        else:
            await update.message.reply_text("Группа не выбрана. Используйте /start для выбора группы.")

    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        if query.data.startswith("group_"):
            group = query.data.split("_")[1]
            user_id = str(query.from_user.id)

            self.user_data[user_id]["group"] = group
            self.save_user_data()

            schedule = self.group_schedule[group]
            await query.edit_message_text(
                f"✅ Вы выбрали группу {group}\n\n"
                f"📅 Расписание:\n"
                f"• Лекция: {schedule['lecture']}\n"
                f"• Семинар: {schedule['seminar']}\n\n"
                f"Теперь вы можете получать лекции с помощью команд /lecture и /lectures",
                parse_mode=ParseMode.HTML
            )
            logger.info(f"Пользователь {user_id} выбрал группу {group}")

    def calculate_reminder_dates(self, lecture_date: datetime, group: str) -> List[datetime]:
        schedule = self.group_schedule[group]

        first_reminder = lecture_date.replace(hour=20, minute=0, second=0, microsecond=0)

        second_reminder = lecture_date + timedelta(days=2)
        second_reminder = second_reminder.replace(hour=10, minute=0, second=0, microsecond=0)

        seminar_day = schedule["seminar"]
        days_to_seminar = {
            "понедельник": 0, "вторник": 1, "среда": 2, "четверг": 3,
            "пятница": 4, "суббота": 5, "воскресенье": 6
        }

        lecture_weekday = lecture_date.weekday()
        seminar_weekday = days_to_seminar[seminar_day]

        days_until_seminar = (seminar_weekday - lecture_weekday) % 7
        if days_until_seminar == 0:
            days_until_seminar = 7

        seminar_date = lecture_date + timedelta(days=days_until_seminar)
        third_reminder = seminar_date - timedelta(days=2)
        third_reminder = third_reminder.replace(hour=18, minute=0, second=0, microsecond=0)

        return [first_reminder, second_reminder, third_reminder]

    async def send_reminder(self, user_id: int, lecture_num: int, reminder_type: str):
        try:
            if lecture_num not in self.lecture_files:
                logger.warning(f"Лекция {lecture_num} не найдена для напоминания")
                return

            file_path = os.path.join(self.theory_folder, self.lecture_files[lecture_num])

            if os.path.exists(file_path):
                reminder_texts = {
                    "first": "🌅 Время повторить теорию! Первое повторение после лекции.",
                    "second": "📚 Время для второго повторения теории!",
                    "third": "🎯 Последнее повторение перед семинаром!"
                }

                message = f"{reminder_texts[reminder_type]}\n\n📖 Лекция {lecture_num}"

                await self.application.bot.send_message(
                    chat_id=user_id,
                    text=message,
                    parse_mode=ParseMode.HTML
                )

                with open(file_path, 'rb') as file:
                    await self.application.bot.send_document(
                        chat_id=user_id,
                        document=file,
                        filename=f"Лекция_{lecture_num}.pdf",
                        caption=f"📖 Лекция {lecture_num}",
                        parse_mode=ParseMode.HTML
                    )
                logger.info(f"Отправлено напоминание {reminder_type} для лекции {lecture_num} пользователю {user_id}")
        except Exception as e:
            logger.error(f"Ошибка отправки напоминания: {e}")

    async def check_reminders(self):
        current_time = datetime.now()

        for user_id, data in self.user_data.items():
            if not data.get("group") or not data.get("lecture_reminders"):
                continue

            for lecture_num, reminders in data["lecture_reminders"].items():
                for reminder in reminders:
                    reminder_time = datetime.fromisoformat(reminder["time"])
                    if (reminder_time <= current_time and
                            not reminder.get("sent", False)):
                        await self.send_reminder(
                            int(user_id),
                            int(lecture_num),
                            reminder["type"]
                        )
                        reminder["sent"] = True
                        self.save_user_data()

    async def reminder_task(self):
        while True:
            try:
                await self.check_reminders()
                await asyncio.sleep(60)
            except Exception as e:
                logger.error(f"Ошибка в reminder_task: {e}")
                await asyncio.sleep(60)

    def run(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            loop.create_task(self.reminder_task())
            logger.info("🚀 Запускаем бота с системой напоминаний...")
            self.application.run_polling()
        except KeyboardInterrupt:
            logger.info("⏹️ Бот остановлен пользователем")
        except Exception as e:
            logger.error(f"💥 Ошибка при запуске бота: {e}")
        finally:
            loop.close()

    def run(self):
        logger.info("🚀 Запускаем бота...")
        self.application.run_polling()


def main():
    if not os.path.exists("images"):
        os.makedirs("images")
        print("📁 Создана папка 'images' для графиков и изображений")

    token = os.getenv("TELEGRAM_BOT_TOKEN")

    if not token:
        print("❌ Ошибка: не найден токен бота.")
        print("💡 Убедитесь, что:")
        print("   1. Файл .env существует в той же папке")
        print("   2. В файле есть строка: TELEGRAM_BOT_TOKEN=ваш_токен")
        print("   3. Вы установили python-dotenv: pip install python-dotenv")
        return

    print(f"✅ Токен получен: {token[:10]}...")

    try:
        bot = StudyBot(token)
        print("🚀 Бот запускается...")
        bot.run()
    except Exception as e:
        print(f"💥 Ошибка при запуске бота: {e}")


if __name__ == "__main__":
    main()