"""
Telegram Bot Service - Core bot functionality with async handlers.

Provides:
- Webhook management
- Message handling
- Daily reminders
- Streak tracking
- Quick quizzes
- Auth linking
- Multilingual support
"""

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, List, Optional

from fastapi import HTTPException
from telegram import (
    Bot,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
    WebAppInfo,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.helpers import escape_markdown

from ..ai import EmbeddingService
from ..config import settings
from ..database import get_db_session
from ..models.document import Document, DocumentStatus
from ..models.quiz import QuestionType, QuizDifficulty
from ..models.telegram import TelegramReminder, TelegramStreak, TelegramUser
from ..models.user import User
from ..services.link_codes import consume_link_code
from ..services.quiz import QuizService
from .access import readable_documents
from .rate_limit import SlidingWindowLimiter

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Telegram users who have not linked an Ilm AI account are backed by a stub
# User row whose address lives under this reserved domain.
PLACEHOLDER_EMAIL_DOMAIN = "placeholder.ilm-ai.com"

# After a stall, catch up on at most this many missed reminder minutes rather
# than sending a long backlog at once.
MAX_REMINDER_CATCH_UP_MINUTES = 15

SUPPORTED_LANGUAGES = frozenset({"en", "uz", "ru"})

# Free-text link codes are guessable input; bound attempts per Telegram account.
LINK_CODE_ATTEMPTS_PER_WINDOW = 5
_link_code_attempts = SlidingWindowLimiter(window_seconds=600)


def is_placeholder_account(user: User) -> bool:
    """True for the stub account created for an unlinked Telegram user."""
    return user.email.lower().endswith(f"@{PLACEHOLDER_EMAIL_DOMAIN}")


# ============================================================================
# Translations / Multilingual Support
# ============================================================================

TRANSLATIONS = {
    "en": {
        "welcome": "🎓 Welcome to Ilm AI, {name}!\n\nI'm your personal learning assistant. I can help you:\n\n📚 Study with daily reminders\n🔥 Track your learning streaks\n🧠 Take quick 5-question quizzes\n📈 Follow your personalized learning plan\n\nUse /help to see all commands.",
        "help": "📖 *Available Commands:*\n\n/start - Start the bot\n/help - Show this help\n/quiz - Start a quick 5-question quiz\n/streak - View your learning streak\n/remind - Set daily reminder time\n/language - Change language\n/unlink - Unlink your account\n\n*Quick Quiz:* Use /quiz to test your knowledge!",
        "quiz_start": "🧠 *Quick Quiz Time!*\n\nYou'll get 5 questions. Answer them all to see your results.\n\nTopic: {topic}\nDifficulty: {difficulty}\n\nReady? Let's begin!",
        "quiz_question": "*Question {current}/{total}*\n\n{question}\n\n{options}",
        "quiz_result": "🎯 *Quiz Complete!*\n\nScore: {score}/{total}\nPercentage: {percentage}%\n\n{feedback}",
        "quiz_feedback_excellent": "🌟 Excellent work! You've mastered this topic.",
        "quiz_feedback_good": "👍 Good job! Keep practicing to improve.",
        "quiz_feedback_average": "📚 Not bad, but there's room for improvement.",
        "quiz_feedback_poor": "💪 Don't give up! Review the material and try again.",
        "streak_info": "🔥 *Your Learning Streak*\n\nCurrent streak: {current} days\nBest streak: {best} days\nLast activity: {last}\n\nKeep it up! Every day counts.",
        "streak_lost": "😔 Your streak has been reset. Start fresh today!",
        "streak_continued": "🔥 Streak continued! You're on day {days}!",
        "reminder_set": "⏰ Daily reminder set for {time}. You'll receive a notification at this time every day.",
        "reminder_disabled": "🔕 Daily reminders disabled.",
        "language_changed": "🌐 Language changed to {language}.",
        "auth_required": "🔐 Please link your Ilm AI account first.\n\nUse the button below or go to Settings > Connected Accounts in the Ilm AI app.",
        "auth_linked": "✅ Your account has been linked successfully!",
        "auth_already_linked": "ℹ️ Your account is already linked.",
        "unlink_confirm": "⚠️ Are you sure you want to unlink your account? You'll stop receiving personalized reminders.",
        "unlinked": "✅ Your account has been unlinked.",
        "daily_reminder": "📚 *Daily Learning Reminder*\n\nHi {name}! Time to continue your learning journey.\n\nToday's goal: {goal}\n\nCurrent streak: 🔥 {streak} days\n\nStart a quick quiz with /quiz",
        "no_activity": "No activity recorded yet. Start with a quiz!",
        "error": "❌ An error occurred: {message}",
        "unknown_command": "❓ Unknown command. Use /help to see available commands.",
    },
    "uz": {
        "welcome": "🎓 Ilm AI ga xush kelibsiz, {name}!\n\nMen sizning shaxsiy o'qituvchi yordamchingizman. Men sizga yordam bera olaman:\n\n📚 Kunlik eslatmalar bilan o'qish\n🔥 O'qish zanjiringizni kuzatish\n🧠 Tezkor 5 savolli viktorinalar\n📈 Shaxsiylashtirilgan o'qish rejasiga amal qilish\n\nBarcha buyruqlarni ko'rish uchun /help dan foydalaning.",
        "help": "📖 *Mavjud Buyruqlar:*\n\n/start - Botni boshlash\n/help - Ushbu yordamni ko'rsatish\n/quiz - Tezkor 5 savolli viktorinani boshlash\n/streak - O'qish zanjiringizni ko'rish\n/remind - Kunlik eslatma vaqtini belgilash\n/language - Tilni o'zgartirish\n/unlink - Hisobni uzish\n\n*Tezkor Viktorina:* Bilimingizni sinash uchun /quiz dan foydalaning!",
        "quiz_start": "🧠 *Tezkor Viktorina Vaqti!*\n\nSiz 5 ta savol olasiz. Natijalarni ko'rish uchun barchasiga javob bering.\n\nMavzu: {topic}\nQiyinchilik: {difficulty}\n\nTayyormisiz? Boshlaymiz!",
        "quiz_question": "*Savol {current}/{total}*\n\n{question}\n\n{options}",
        "quiz_result": "🎯 *Viktorina Tugadi!*\n\nNatija: {score}/{total}\nFoiz: {percentage}%\n\n{feedback}",
        "quiz_feedback_excellent": "🌟 A'lo ish! Siz ushbu mavzuni o'zlashtirdingiz.",
        "quiz_feedback_good": "👍 Yaxshi ish! Yaxshilash uchun mashq qiling.",
        "quiz_feedback_average": "📚 Yomon emas, lekin yaxshilash uchun joy bor.",
        "quiz_feedback_poor": "💪 Taslim bo'lmang! Materialni qayta ko'rib chiqing va qayta urinib ko'ring.",
        "streak_info": "🔥 *Sizning O'qish Zanjiringiz*\n\nJoriy zanjir: {current} kun\nEng yaxshi zanjir: {best} kun\nOxirgi faollik: {last}\n\nDavom eting! Har bir kun muhim.",
        "streak_lost": "😔 Zanjiringiz tiklandi. Bugun yangidan boshlang!",
        "streak_continued": "🔥 Zanjir davom etmoqda! Siz {days} kundasiz!",
        "reminder_set": "⏰ Kunlik eslatma {time} ga belgilandi. Siz har kuni shu vaqtda bildirishnoma olasiz.",
        "reminder_disabled": "🔕 Kunlik eslatmalar o'chirilgan.",
        "language_changed": "🌐 Til {language} ga o'zgartirildi.",
        "auth_required": "🔐 Iltimos, avval Ilm AI hisobingizni ulang.\n\nQuyidagi tugmadan foydalaning yoki Ilm AI ilovasida Sozlamalar > Ulangan Hisoblar ga o'ting.",
        "auth_linked": "✅ Hisobingiz muvaffaqiyatli ulandi!",
        "auth_already_linked": "ℹ️ Hisobingiz allaqachon ulangan.",
        "unlink_confirm": "⚠️ Hisobni uzishga ishonchingiz komilmi? Siz shaxsiylashtirilgan eslatmalarni olishni to'xtatasiz.",
        "unlinked": "✅ Hisobingiz uzildi.",
        "daily_reminder": "📚 *Kunlik O'qish Eslatmasi*\n\nAssalomu alaykum, {name}! O'qish safaringizni davom ettirish vaqti keldi.\n\nBugungi maqsad: {goal}\n\nJoriy zanjir: 🔥 {streak} kun\n\n/quiz bilan tezkor viktorinani boshlang",
        "no_activity": "Hali faollik qayd etilmagan. Viktorina bilan boshlang!",
        "error": "❌ Xatolik yuz berdi: {message}",
        "unknown_command": "❓ Noma'lum buyruq. Mavjud buyruqlarni ko'rish uchun /help dan foydalaning.",
    },
    "ru": {
        "welcome": "🎓 Добро пожаловать в Ilm AI, {name}!\n\nЯ ваш персональный помощник по обучению. Я могу помочь вам:\n\n📚 Учиться с ежедневными напоминаниями\n🔥 Отслеживать учебные серии\n🧠 Проходить быстрые 5-вопросные викторины\n📈 Следовать персонализированному учебному плану\n\nИспользуйте /help, чтобы увидеть все команды.",
        "help": "📖 *Доступные команды:*\n\n/start - Запустить бота\n/help - Показать эту справку\n/quiz - Начать быструю 5-вопросную викторину\n/streak - Посмотреть учебную серию\n/remind - Установить время ежедневного напоминания\n/language - Изменить язык\n/unlink - Отвязать аккаунт\n\n*Быстрая викторина:* Используйте /quiz, чтобы проверить свои знания!",
        "quiz_start": "🧠 *Время быстрой викторины!*\n\nВы получите 5 вопросов. Ответьте на все, чтобы увидеть результаты.\n\nТема: {topic}\nСложность: {difficulty}\n\nГотовы? Начнем!",
        "quiz_question": "*Вопрос {current}/{total}*\n\n{question}\n\n{options}",
        "quiz_result": "🎯 *Викторина завершена!*\n\nБалл: {score}/{total}\nПроцент: {percentage}%\n\n{feedback}",
        "quiz_feedback_excellent": "🌟 Отличная работа! Вы освоили эту тему.",
        "quiz_feedback_good": "👍 Хорошая работа! Продолжайте практиковаться.",
        "quiz_feedback_average": "📚 Неплохо, но есть куда стремиться.",
        "quiz_feedback_poor": "💪 Не сдавайтесь! Повторите материал и попробуйте снова.",
        "streak_info": "🔥 *Ваша учебная серия*\n\nТекущая серия: {current} дней\nЛучшая серия: {best} дней\nПоследняя активность: {last}\n\nТак держать! Каждый день важен.",
        "streak_lost": "😔 Ваша серия сброшена. Начните заново сегодня!",
        "streak_continued": "🔥 Серия продолжается! Вы на {days} дне!",
        "reminder_set": "⏰ Ежедневное напоминание установлено на {time}. Вы будете получать уведомление в это время каждый день.",
        "reminder_disabled": "🔕 Ежедневные напоминания отключены.",
        "language_changed": "🌐 Язык изменен на {language}.",
        "auth_required": "🔐 Пожалуйста, сначала привяжите ваш аккаунт Ilm AI.\n\nИспользуйте кнопку ниже или перейдите в Настройки > Подключенные аккаунты в приложении Ilm AI.",
        "auth_linked": "✅ Ваш аккаунт успешно привязан!",
        "auth_already_linked": "ℹ️ Ваш аккаунт уже привязан.",
        "unlink_confirm": "⚠️ Вы уверены, что хотите отвязать аккаунт? Вы перестанете получать персонализированные напоминания.",
        "unlinked": "✅ Ваш аккаунт отвязан.",
        "daily_reminder": "📚 *Ежедневное напоминание об обучении*\n\nПривет, {name}! Пришло время продолжить ваше учебное путешествие.\n\nСегодняшняя цель: {goal}\n\nТекущая серия: 🔥 {streak} дней\n\nНачните быструю викторину с /quiz",
        "no_activity": "Активность еще не зафиксирована. Начните с викторины!",
        "error": "❌ Произошла ошибка: {message}",
        "unknown_command": "❓ Неизвестная команда. Используйте /help, чтобы увидеть доступные команды.",
    },
}


def get_text(language: str, key: str, **kwargs) -> str:
    """Get translated text with optional formatting."""
    lang = language if language in TRANSLATIONS else "en"
    text = TRANSLATIONS[lang].get(key, TRANSLATIONS["en"].get(key, key))
    if kwargs:
        try:
            text = text.format(**kwargs)
        except KeyError:
            pass
    return text


# ============================================================================
# Telegram Bot Service
# ============================================================================


class TelegramBotService:
    """Main Telegram bot service with async handlers."""

    def __init__(self):
        self.application: Optional[Application] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the Telegram bot application."""
        if self._initialized:
            return

        if not settings.telegram_bot_token:
            logger.warning("Telegram bot token not configured, bot disabled")
            return

        # Create the Application
        self.application = Application.builder().token(settings.telegram_bot_token).build()

        # Register handlers
        self.application.add_handler(CommandHandler("start", self.cmd_start))
        self.application.add_handler(CommandHandler("help", self.cmd_help))
        self.application.add_handler(CommandHandler("quiz", self.cmd_quiz))
        self.application.add_handler(CommandHandler("streak", self.cmd_streak))
        self.application.add_handler(CommandHandler("remind", self.cmd_remind))
        self.application.add_handler(CommandHandler("language", self.cmd_language))
        self.application.add_handler(CommandHandler("unlink", self.cmd_unlink))
        self.application.add_handler(
            CallbackQueryHandler(self.callback_handler, pattern=r"^(quiz_|auth_|lang_|remind_)")
        )
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.message_handler)
        )

        await self.application.initialize()
        self._initialized = True
        logger.info("Telegram bot initialized successfully")

    async def start_webhook(self, webhook_url: str) -> None:
        """Start the bot in webhook mode."""
        await self.initialize()

        if not self.application:
            raise RuntimeError("Bot not initialized")

        # Delete any existing webhook
        await self.application.bot.delete_webhook()

        # Set the webhook
        await self.application.bot.set_webhook(
            url=webhook_url, secret_token=settings.telegram_webhook_secret
        )
        logger.info("Telegram webhook set to: %s", webhook_url)

    async def stop_webhook(self) -> None:
        """Stop the bot and delete the webhook."""
        if self.application:
            await self.application.bot.delete_webhook()
            await self.application.stop()
            logger.info("Telegram webhook deleted and bot stopped")

    async def start_polling(self) -> None:
        """Start the bot in polling mode (local development — no public URL needed)."""
        await self.initialize()

        if not self.application:
            raise RuntimeError("Bot not initialized")

        # Polling and webhooks are mutually exclusive on Telegram's side
        await self.application.bot.delete_webhook()

        await self.application.start()
        await self.application.updater.start_polling(drop_pending_updates=True)
        logger.info("Telegram bot polling for updates (development mode)")

    async def stop_polling(self) -> None:
        """Stop polling mode."""
        if self.application and self.application.updater.running:
            await self.application.updater.stop()
            await self.application.stop()
            logger.info("Telegram bot polling stopped")

    async def process_update(self, update_data: dict) -> None:
        """Process an incoming webhook update."""
        if not self.application:
            await self.initialize()

        update = Update.de_json(update_data, self.application.bot)
        await self.application.process_update(update)

    # -------------------------------------------------------------------------
    # Database Helpers
    # -------------------------------------------------------------------------

    @staticmethod
    def get_db() -> "Session":
        """Get a database session."""
        return get_db_session()

    def get_telegram_user(
        self, telegram_id: str, db: Optional["Session"] = None
    ) -> Optional[TelegramUser]:
        """Get or create a TelegramUser by telegram_id."""
        close_db = False
        if db is None:
            db = self.get_db()
            close_db = True

        try:
            user = db.query(TelegramUser).filter(TelegramUser.telegram_id == telegram_id).first()
            return user
        finally:
            if close_db:
                db.close()

    def get_or_create_telegram_user(
        self,
        telegram_id: str,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        language_code: Optional[str] = None,
        db: Optional["Session"] = None,
    ) -> TelegramUser:
        """Get or create a TelegramUser."""
        close_db = False
        if db is None:
            db = self.get_db()
            close_db = True

        try:
            user = db.query(TelegramUser).filter(TelegramUser.telegram_id == telegram_id).first()

            if not user:
                # Create a placeholder user if no linked account exists
                # The user will need to link their account
                placeholder_user = User(
                    email=f"telegram_{telegram_id}@{PLACEHOLDER_EMAIL_DOMAIN}",
                    full_name=f"{first_name or ''} {last_name or ''}".strip() or "Telegram User",
                )
                db.add(placeholder_user)
                db.flush()

                user = TelegramUser(
                    user_id=placeholder_user.id,
                    telegram_id=telegram_id,
                    telegram_username=username,
                    telegram_first_name=first_name,
                    telegram_last_name=last_name,
                    language_code=language_code or "en",
                )
                db.add(user)
                # Flush so user.id is assigned before the streak references it
                db.flush()

                # Initialize streak
                streak = TelegramStreak(telegram_user_id=user.id)
                db.add(streak)

            else:
                # Update user info
                user.telegram_username = username
                user.telegram_first_name = first_name
                user.telegram_last_name = last_name
                if language_code:
                    user.language_code = language_code
                user.last_interaction_at = datetime.now(timezone.utc)

            db.commit()
            db.refresh(user)
            return user
        except Exception:
            db.rollback()
            logger.exception("Creating or updating Telegram user %s failed", telegram_id)
            raise
        finally:
            if close_db:
                db.close()

    def get_streak(
        self, telegram_user: TelegramUser, db: Optional["Session"] = None
    ) -> TelegramStreak:
        """Get or create streak for a TelegramUser."""
        close_db = False
        if db is None:
            db = self.get_db()
            close_db = True

        try:
            streak = (
                db.query(TelegramStreak)
                .filter(TelegramStreak.telegram_user_id == telegram_user.id)
                .first()
            )

            if not streak:
                streak = TelegramStreak(telegram_user_id=telegram_user.id)
                db.add(streak)
                db.commit()
                db.refresh(streak)

            return streak
        finally:
            if close_db:
                db.close()

    # -------------------------------------------------------------------------
    # Streak Management
    # -------------------------------------------------------------------------

    def record_activity(
        self, telegram_user: TelegramUser, db: Optional["Session"] = None
    ) -> TelegramStreak:
        """Record daily activity and update streak."""
        close_db = False
        if db is None:
            db = self.get_db()
            close_db = True

        try:
            streak = self.get_streak(telegram_user, db)
            today = datetime.now(timezone.utc).date().isoformat()

            # Parse activity log
            activity_log = {}
            if streak.activity_log:
                try:
                    activity_log = json.loads(streak.activity_log)
                except json.JSONDecodeError:
                    activity_log = {}

            # Check if already recorded today
            if today in activity_log:
                return streak

            # Record today's activity
            activity_log[today] = True
            streak.activity_log = json.dumps(activity_log)

            # Calculate streak
            today_date = datetime.now(timezone.utc).date()
            consecutive_days = 0
            current_date = today_date

            while True:
                date_str = current_date.isoformat()
                if date_str in activity_log:
                    consecutive_days += 1
                    current_date -= timedelta(days=1)
                else:
                    break

            streak.current_streak = consecutive_days
            streak.best_streak = max(streak.best_streak, consecutive_days)
            streak.last_activity_date = datetime.now(timezone.utc)

            db.commit()
            db.refresh(streak)
            return streak
        except Exception:
            db.rollback()
            logger.exception("Recording activity failed for Telegram user %s", telegram_user.id)
            raise
        finally:
            if close_db:
                db.close()

    # -------------------------------------------------------------------------
    # Command Handlers
    # -------------------------------------------------------------------------

    def unlink(self, telegram_user: TelegramUser, db: "Session") -> None:
        """Detach this Telegram account from the Ilm AI account it was linked to.

        Flipping is_active alone is not enough: every bot command reads data
        through telegram_user.user_id, so the row is pointed back at this
        Telegram ID's own placeholder account before it is deactivated.
        """
        placeholder_email = f"telegram_{telegram_user.telegram_id}@{PLACEHOLDER_EMAIL_DOMAIN}"
        placeholder = db.query(User).filter(User.email == placeholder_email).first()
        if placeholder is None:
            placeholder = User(
                email=placeholder_email,
                full_name=telegram_user.telegram_first_name or "Telegram User",
            )
            db.add(placeholder)
            db.flush()
        telegram_user.user_id = placeholder.id
        telegram_user.is_active = False
        db.commit()

    @staticmethod
    def has_data_access(telegram_user: TelegramUser) -> bool:
        """True when the bot may read the linked account's documents."""
        user = telegram_user.user
        return bool(
            telegram_user.is_active
            and user is not None
            and user.is_active
            and not is_placeholder_account(user)
        )

    def try_link_with_code(self, telegram_user: TelegramUser, code: str, db: "Session") -> bool:
        """Redeem a link code and attach this Telegram account to the user.

        Returns True when the account was linked.
        """
        user_id = consume_link_code(code)
        if user_id is None:
            return False

        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return False

        telegram_user.user_id = user.id
        telegram_user.is_active = True
        if user.preferred_language:
            telegram_user.language_code = user.preferred_language
        db.commit()
        db.refresh(telegram_user)
        logger.info("Linked Telegram %s to user id=%s", telegram_user.telegram_id, user.id)
        return True

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /start command (optionally with a deep-link link code)."""
        if not update.effective_user:
            return

        db = self.get_db()
        try:
            telegram_user = self.get_or_create_telegram_user(
                telegram_id=str(update.effective_user.id),
                username=update.effective_user.username,
                first_name=update.effective_user.first_name,
                last_name=update.effective_user.last_name,
                language_code=update.effective_user.language_code,
                db=db,
            )

            # Deep link: t.me/<bot>?start=<link_code>
            if context.args:
                try:
                    linked = self.try_link_with_code(telegram_user, context.args[0], db)
                except HTTPException as exc:
                    if exc.status_code != 503:
                        raise
                    await update.message.reply_text(
                        "⚠️ Account linking is temporarily unavailable. Please try again later."
                    )
                    return
                if linked:
                    await update.message.reply_text(
                        get_text(telegram_user.language_code, "auth_linked")
                    )
                    return
                await update.message.reply_text(
                    "❌ Invalid or expired link code. Generate a new one in the Ilm AI app."
                )
                return

            # Names are user-controlled; unescaped "_" or "*" breaks Markdown parsing.
            name = escape_markdown(telegram_user.telegram_first_name or "learner")
            text = get_text(telegram_user.language_code, "welcome", name=name)

            # If not linked to a real account, show auth button
            keyboard = []
            if not telegram_user.user.is_verified or is_placeholder_account(telegram_user.user):
                keyboard.append(
                    [
                        InlineKeyboardButton(
                            "🔗 Link Account",
                            callback_data="auth_link",
                        )
                    ]
                )

            await update.message.reply_text(
                text,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard) if keyboard else None,
            )
        finally:
            db.close()

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /help command."""
        if not update.effective_user:
            return

        telegram_user = self.get_telegram_user(str(update.effective_user.id))
        if not telegram_user:
            await update.message.reply_text(get_text("en", "auth_required"))
            return

        text = get_text(telegram_user.language_code, "help")
        await update.message.reply_text(text, parse_mode="Markdown")

    async def cmd_quiz(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /quiz command - start a quick 5-question quiz."""
        if not update.effective_user:
            return

        db = self.get_db()
        try:
            telegram_user = self.get_telegram_user(str(update.effective_user.id), db=db)
            if not telegram_user or not self.has_data_access(telegram_user):
                language = telegram_user.language_code if telegram_user else "en"
                await update.message.reply_text(get_text(language, "auth_required"))
                return

            # Check if user has linked account with processed documents
            user_documents = (
                db.query(Document)
                .filter(
                    readable_documents(telegram_user.user_id),
                    Document.status == DocumentStatus.COMPLETED,
                )
                .order_by(Document.created_at.desc())
                .limit(3)
                .all()
            )

            if not user_documents:
                await update.message.reply_text(
                    get_text(
                        telegram_user.language_code,
                        "error",
                        message="No study materials found. Upload documents first to generate quizzes.",
                    )
                )
                return

            # Generate a quick MCQ-only quiz that can be answered with Telegram buttons.
            quiz_service = QuizService(db=db, embedding_service=EmbeddingService())
            # Generation is a blocking model call; keep it off the event loop
            # so one /quiz does not stall every other bot update and API request.
            quiz = await asyncio.to_thread(
                quiz_service.generate_quiz,
                user_id=telegram_user.user_id,
                document_ids=[document.id for document in user_documents],
                num_questions=5,
                difficulty=QuizDifficulty.MEDIUM,
                question_types=[QuestionType.MCQ],
                language=telegram_user.language_code,
            )

            questions = []
            for question in sorted(quiz.questions, key=lambda item: item.order_index):
                options = [
                    option
                    for option in [
                        question.option_a,
                        question.option_b,
                        question.option_c,
                        question.option_d,
                    ]
                    if option
                ]
                if not options:
                    continue

                if not question.correct_answer:
                    continue

                correct_index = ord(question.correct_answer.upper()[0]) - ord("A")
                if correct_index < 0 or correct_index >= len(options):
                    continue

                questions.append(
                    {
                        "question": question.question_text,
                        "options": options,
                        "correct_index": correct_index,
                    }
                )

            if not questions:
                await update.message.reply_text(
                    get_text(
                        telegram_user.language_code,
                        "error",
                        message="Could not create a button-based quiz from your documents yet.",
                    )
                )
                return

            # Store quiz state in context
            context.user_data["quiz"] = {
                "questions": questions,
                "current": 0,
                "answers": [],
                "quiz_id": quiz.id,
            }

            # Send first question
            await self._send_quiz_question(update, context, telegram_user)
        finally:
            db.close()

    async def _send_quiz_question(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE, telegram_user: TelegramUser
    ) -> None:
        """Send a quiz question."""
        quiz_data = context.user_data.get("quiz", {})
        questions = quiz_data.get("questions", [])
        current = quiz_data.get("current", 0)

        if current >= len(questions):
            await self._show_quiz_results(update, context, telegram_user)
            return

        question = questions[current]
        lang = telegram_user.language_code

        # Format options
        options_text = ""
        keyboard = []
        for i, option in enumerate(question.get("options", [])):
            options_text += f"{chr(65 + i)}) {option}\n"
            keyboard.append(
                [InlineKeyboardButton(f"{chr(65 + i)}) {option}", callback_data=f"quiz_{i}")]
            )

        text = get_text(
            lang,
            "quiz_question",
            current=current + 1,
            total=len(questions),
            question=question.get("question", ""),
            options=options_text,
        )

        if update.callback_query:
            await update.callback_query.message.reply_text(
                text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.message.reply_text(
                text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard)
            )

    async def _show_quiz_results(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE, telegram_user: TelegramUser
    ) -> None:
        """Show quiz results."""
        quiz_data = context.user_data.get("quiz", {})
        questions = quiz_data.get("questions", [])
        answers = quiz_data.get("answers", [])

        score = sum(1 for q, a in zip(questions, answers) if q.get("correct_index") == a)
        total = len(questions)
        percentage = (score / total * 100) if total > 0 else 0

        # Determine feedback
        if percentage >= 90:
            feedback_key = "quiz_feedback_excellent"
        elif percentage >= 70:
            feedback_key = "quiz_feedback_good"
        elif percentage >= 50:
            feedback_key = "quiz_feedback_average"
        else:
            feedback_key = "quiz_feedback_poor"

        feedback = get_text(telegram_user.language_code, feedback_key)

        text = get_text(
            telegram_user.language_code,
            "quiz_result",
            score=score,
            total=total,
            percentage=int(percentage),
            feedback=feedback,
        )

        # Record activity for streak
        self.record_activity(telegram_user)

        if update.callback_query:
            await update.callback_query.message.reply_text(text, parse_mode="Markdown")
        else:
            await update.message.reply_text(text, parse_mode="Markdown")

        # Clear quiz data
        context.user_data.pop("quiz", None)

    async def cmd_streak(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /streak command."""
        if not update.effective_user:
            return

        db = self.get_db()
        try:
            telegram_user = self.get_telegram_user(str(update.effective_user.id), db=db)
            if not telegram_user:
                await update.message.reply_text(get_text("en", "auth_required"))
                return

            streak = self.get_streak(telegram_user, db=db)

            last_activity = "Never"
            if streak.last_activity_date:
                last_activity = streak.last_activity_date.strftime("%b %d, %Y")

            text = get_text(
                telegram_user.language_code,
                "streak_info",
                current=streak.current_streak,
                best=streak.best_streak,
                last=last_activity,
            )

            await update.message.reply_text(text, parse_mode="Markdown")
        finally:
            db.close()

    async def cmd_remind(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /remind command - set daily reminder time."""
        if not update.effective_user:
            return

        db = self.get_db()
        try:
            telegram_user = self.get_telegram_user(str(update.effective_user.id), db=db)
            if not telegram_user:
                await update.message.reply_text(get_text("en", "auth_required"))
                return

            # Show time selection keyboard
            times = [
                ("08:00", "🌅 8:00 AM"),
                ("09:00", "🌅 9:00 AM"),
                ("12:00", "☀️ 12:00 PM"),
                ("15:00", "🌤️ 3:00 PM"),
                ("18:00", "🌆 6:00 PM"),
                ("20:00", "🌙 8:00 PM"),
                ("21:00", "🌙 9:00 PM"),
                ("disable", "🔕 Disable"),
            ]

            keyboard = []
            for i in range(0, len(times), 2):
                row = []
                time_val, label = times[i]
                row.append(InlineKeyboardButton(label, callback_data=f"remind_{time_val}"))
                if i + 1 < len(times):
                    time_val2, label2 = times[i + 1]
                    row.append(InlineKeyboardButton(label2, callback_data=f"remind_{time_val2}"))
                keyboard.append(row)

            await update.message.reply_text(
                "⏰ Select your daily reminder time (UTC):",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        finally:
            db.close()

    async def cmd_language(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /language command."""
        if not update.effective_user:
            return

        telegram_user = self.get_telegram_user(str(update.effective_user.id))
        if not telegram_user:
            await update.message.reply_text(get_text("en", "auth_required"))
            return

        languages = [
            ("en", "🇬🇧 English"),
            ("uz", "🇺🇿 O'zbek"),
            ("ru", "🇷🇺 Русский"),
        ]

        keyboard = []
        for lang_code, label in languages:
            current = "✓" if telegram_user.language_code == lang_code else ""
            keyboard.append(
                [InlineKeyboardButton(f"{label} {current}", callback_data=f"lang_{lang_code}")]
            )

        await update.message.reply_text(
            "🌐 Select your preferred language:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    async def cmd_unlink(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle /unlink command."""
        if not update.effective_user:
            return

        telegram_user = self.get_telegram_user(str(update.effective_user.id))
        if not telegram_user:
            await update.message.reply_text(get_text("en", "auth_required"))
            return

        keyboard = [
            [
                InlineKeyboardButton("✅ Yes, unlink", callback_data="auth_unlink_confirm"),
                InlineKeyboardButton("❌ Cancel", callback_data="auth_unlink_cancel"),
            ]
        ]

        await update.message.reply_text(
            get_text(telegram_user.language_code, "unlink_confirm"),
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    # -------------------------------------------------------------------------
    # Callback Query Handler
    # -------------------------------------------------------------------------

    async def callback_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle inline button callbacks."""
        query = update.callback_query
        await query.answer()

        data = query.data
        db = self.get_db()

        try:
            telegram_user = self.get_telegram_user(str(query.from_user.id), db=db)
            if not telegram_user:
                await query.message.reply_text(get_text("en", "auth_required"))
                return

            # Quiz answer handling
            if data.startswith("quiz_"):
                answer_index = int(data.split("_")[1])
                quiz_data = context.user_data.get("quiz", {})
                answers = quiz_data.get("answers", [])
                answers.append(answer_index)
                quiz_data["answers"] = answers
                quiz_data["current"] = quiz_data.get("current", 0) + 1
                context.user_data["quiz"] = quiz_data

                await self._send_quiz_question(update, context, telegram_user)

            # Auth linking
            elif data == "auth_link":
                # Link codes are issued by the web app and redeemed here, never
                # the other way round.
                await query.message.reply_text(
                    get_text(telegram_user.language_code, "auth_required")
                )

            elif data == "auth_unlink_confirm":
                self.unlink(telegram_user, db)
                await query.message.reply_text(get_text(telegram_user.language_code, "unlinked"))

            elif data == "auth_unlink_cancel":
                await query.message.edit_text("Operation cancelled.")

            # Language selection
            elif data.startswith("lang_"):
                new_lang = data.split("_", 1)[1]
                # Callback data is client-supplied; only accept offered languages.
                if new_lang not in SUPPORTED_LANGUAGES:
                    return
                telegram_user.language_code = new_lang
                db.commit()

                lang_names = {"en": "English", "uz": "O'zbek", "ru": "Русский"}
                await query.message.reply_text(
                    get_text(
                        new_lang, "language_changed", language=lang_names.get(new_lang, new_lang)
                    )
                )

            # Reminder time selection
            elif data.startswith("remind_"):
                time_val = data.split("_")[1]
                if time_val == "disable":
                    telegram_user.notifications_enabled = False
                    telegram_user.reminder_time = None
                    db.commit()
                    await query.message.reply_text(
                        get_text(telegram_user.language_code, "reminder_disabled")
                    )
                else:
                    # Callback data comes from the client; accept only HH:MM.
                    try:
                        datetime.strptime(time_val, "%H:%M")
                    except ValueError:
                        logger.warning("Ignoring malformed reminder time from callback data")
                        return
                    telegram_user.notifications_enabled = True
                    telegram_user.reminder_time = time_val
                    db.commit()
                    await query.message.reply_text(
                        get_text(
                            telegram_user.language_code, "reminder_set", time=f"{time_val} UTC"
                        )
                    )

        finally:
            db.close()

    # -------------------------------------------------------------------------
    # Message Handler
    # -------------------------------------------------------------------------

    async def message_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Handle regular text messages."""
        if not update.effective_user or not update.message:
            return

        # Check if in quiz mode
        if context.user_data.get("quiz"):
            # Ignore text messages during quiz (use buttons instead)
            return

        text = (update.message.text or "").strip()

        # A bare 8-character code is treated as an account link code
        if re.fullmatch(r"[A-Za-z0-9]{8}", text):
            try:
                _link_code_attempts.check(update.effective_user.id, LINK_CODE_ATTEMPTS_PER_WINDOW)
            except HTTPException:
                await update.message.reply_text(
                    "⏳ Too many link attempts. Please wait a few minutes and try again."
                )
                return
            db = self.get_db()
            try:
                telegram_user = self.get_or_create_telegram_user(
                    telegram_id=str(update.effective_user.id),
                    username=update.effective_user.username,
                    first_name=update.effective_user.first_name,
                    last_name=update.effective_user.last_name,
                    language_code=update.effective_user.language_code,
                    db=db,
                )
                try:
                    linked = self.try_link_with_code(telegram_user, text, db)
                except HTTPException as exc:
                    if exc.status_code != 503:
                        raise
                    await update.message.reply_text(
                        "⚠️ Account linking is temporarily unavailable. Please try again later."
                    )
                    return
                if linked:
                    await update.message.reply_text(
                        get_text(telegram_user.language_code, "auth_linked")
                    )
                    return
                await update.message.reply_text(
                    "❌ Invalid or expired link code. Generate a new one in the Ilm AI app."
                )
                return
            finally:
                db.close()

        telegram_user = self.get_telegram_user(str(update.effective_user.id))
        if not telegram_user:
            return

        # Echo or process message
        # For now, just acknowledge
        await update.message.reply_text(
            get_text(
                telegram_user.language_code,
                "unknown_command",
            )
        )

    # -------------------------------------------------------------------------
    # Daily Reminders
    # -------------------------------------------------------------------------

    async def send_daily_reminders(self, reminder_times: Optional[List[str]] = None) -> int:
        """Send daily reminders to users whose reminder time is due.

        Args:
            reminder_times: "HH:MM" values (UTC) to send for. Defaults to the
                current UTC minute.

        Returns:
            Number of reminders sent.
        """
        if not self.application:
            await self.initialize()

        db = self.get_db()
        sent_count = 0

        try:
            now = datetime.now(timezone.utc)
            if reminder_times is None:
                reminder_times = [now.strftime("%H:%M")]

            users = (
                db.query(TelegramUser)
                .filter(
                    TelegramUser.is_active.is_(True),
                    TelegramUser.notifications_enabled.is_(True),
                    TelegramUser.reminder_time.in_(reminder_times),
                )
                .all()
            )

            for telegram_user in users:
                try:
                    name = escape_markdown(telegram_user.telegram_first_name or "learner")

                    # Get streak
                    streak = self.get_streak(telegram_user, db=db)

                    # Get today's learning goal (simplified)
                    goal = "Complete a quick quiz and review your notes"

                    text = get_text(
                        telegram_user.language_code,
                        "daily_reminder",
                        name=name,
                        goal=goal,
                        streak=streak.current_streak,
                    )

                    await self.application.bot.send_message(
                        chat_id=telegram_user.telegram_id,
                        text=text,
                        parse_mode="Markdown",
                    )

                    # Record reminder
                    reminder = TelegramReminder(
                        telegram_user_id=telegram_user.id,
                        reminder_type="daily",
                        title="Daily Learning Reminder",
                        message=text,
                        scheduled_at=now,
                        sent_at=now,
                        status="sent",
                    )
                    db.add(reminder)
                    sent_count += 1

                except Exception as e:
                    # One unreachable chat (blocked bot, deleted account) must
                    # not stop the reminders for everyone after it.
                    logger.exception("Sending reminder to %s failed", telegram_user.telegram_id)

                    # Record failed reminder
                    reminder = TelegramReminder(
                        telegram_user_id=telegram_user.id,
                        reminder_type="daily",
                        title="Daily Learning Reminder",
                        message="",
                        scheduled_at=now,
                        status="failed",
                        error_message=str(e),
                    )
                    db.add(reminder)

            db.commit()
            return sent_count

        except Exception:
            db.rollback()
            logger.exception("Sending daily reminders failed")
            raise
        finally:
            db.close()


# Global bot instance
telegram_bot = TelegramBotService()


# ============================================================================
# Background Task for Daily Reminders
# ============================================================================


def due_reminder_times(last_sent_minute: datetime, now: datetime) -> List[str]:
    """ "HH:MM" for every minute after `last_sent_minute` up to and including `now`.

    The scheduler wakes roughly once a minute, but sleeping plus the work itself
    drifts, so matching only the current minute would skip some minutes
    entirely. Covering the whole elapsed span sends each minute exactly once.
    """
    current_minute = now.replace(second=0, microsecond=0)
    earliest = current_minute - timedelta(minutes=MAX_REMINDER_CATCH_UP_MINUTES - 1)
    minute = max(last_sent_minute + timedelta(minutes=1), earliest)
    due = []
    while minute <= current_minute:
        due.append(minute.strftime("%H:%M"))
        minute += timedelta(minutes=1)
    return due


async def reminder_scheduler() -> None:
    """Background task that sends each minute's daily reminders exactly once."""
    last_sent_minute = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    while True:
        await asyncio.sleep(60)
        if not telegram_bot.application:
            continue
        now = datetime.now(timezone.utc)
        reminder_times = due_reminder_times(last_sent_minute, now)
        if not reminder_times:
            continue
        try:
            sent = await telegram_bot.send_daily_reminders(reminder_times)
        except Exception:
            # Keep the scheduler alive; these minutes are retried on the next
            # tick because last_sent_minute has not advanced.
            logger.exception("Reminder scheduler tick failed")
            continue
        last_sent_minute = now.replace(second=0, microsecond=0)
        if sent > 0:
            logger.info("Sent %d daily reminders", sent)
