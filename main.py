
import telebot
import random
from telebot import types
from config import TOKEN
import database as db

bot = telebot.TeleBot(TOKEN)

known_users = []
userStep = {}

def show_hint(*lines):
    return '\n'.join(lines)

def show_target(data):
    return f"{data['target_word']} -> {data['translate_word']}"

class Command:
    ADD_WORD = 'Добавить слово ➕'
    DELETE_WORD = 'Удалить слово 🔙'
    NEXT = 'Дальше ⏭'
    CANCEL = 'Отмена ❌'


def get_user_step(uid):
    if uid in userStep:
        return userStep[uid]
    else:
        known_users.append(uid)
        userStep[uid] = 0
        print("New user detected, who hasn't used \"/start\" yet")
        return 0


@bot.message_handler(commands=['cards', 'start'])
def create_cards(message):
    cid = message.chat.id
    if cid not in known_users:
        known_users.append(cid)
        userStep[cid] = 0
        bot.send_message(cid, "Привет 👋 Давай попрактикуемся в английском языке.")

    words = db.get_words_by_user(cid)

    if not words:
        markup = types.ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
        add_word_btn = types.KeyboardButton(Command.ADD_WORD)
        markup.add(add_word_btn)
        bot.send_message(cid, "У вас пока нет слов в словаре. Добавьте слова!", reply_markup=markup)
        return

    word = random.choice(words)
    target_word = word.english_word
    translate = word.russian_word
    # Получаем все английские слова пользователя
    all_english_words = [w.english_word for w in words]
    # Создаем список вариантов (правильный + 3 случайных неправильных)
    options = [target_word]
    # Фильтруем слова, исключая правильный ответ
    other_words = [w for w in all_english_words if w != target_word]
    # Берем до 3 случайных слов из оставшихся
    if len(other_words) > 3:
        options.extend(random.sample(other_words, 3))
    else:
        options.extend(other_words)
    # Перемешиваем варианты
    random.shuffle(options)
    # Создаем кнопки
    markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    buttons = [types.KeyboardButton(opt) for opt in options]
    buttons.append(types.KeyboardButton(Command.NEXT))
    buttons.append(types.KeyboardButton(Command.ADD_WORD))
    buttons.append(types.KeyboardButton(Command.DELETE_WORD))

    markup.add(*buttons)

    greeting = f"Выбери перевод слова:\n🇷🇺 {translate}"
    bot.send_message(message.chat.id, greeting, reply_markup=markup)

    userStep[cid] = {'target_word': target_word, 'translate_word': translate, 'options': options}


@bot.message_handler(func=lambda message: message.text == Command.NEXT)
def next_cards(message):
    create_cards(message)


@bot.message_handler(func=lambda message: message.text == Command.DELETE_WORD)
def delete_word(message):
    cid = message.chat.id
    if cid in userStep and isinstance(userStep[cid], dict) and 'target_word' in userStep[cid]:
        target_word = userStep[cid]['target_word']
        user = db.get_or_create_user(cid, message.from_user.username)
        success = db.delete_word_from_user(user.id, target_word)
        if success:
            bot.send_message(cid, f"Слово '{target_word}' удалено.")
        else:
            bot.send_message(cid, f"Слово '{target_word}' не найдено.")
    else:
        bot.send_message(cid, "Нет активных карточек для удаления.")
    create_cards(message) # Обновляем карточки


@bot.message_handler(func=lambda message: message.text == Command.ADD_WORD)
def add_word(message):
    cid = message.chat.id
    userStep[cid] = 'waiting_for_english'  #указываем, что ждем английское слово
    # Создаем клавиатуру с кнопкой отмены
    markup = types.ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    cancel_btn = types.KeyboardButton(Command.CANCEL)
    markup.add(cancel_btn)

    bot.send_message(cid, "Введите английское слово:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == Command.CANCEL)
def cancel_operation(message):
    cid = message.chat.id
    if userStep.get(cid) in ['waiting_for_english', 'waiting_for_russian']:
        userStep[cid] = 0
        bot.send_message(cid, "Операция отменена.")
        create_cards(message)

@bot.message_handler(func=lambda message: True, content_types=['text'])
def message_reply(message):
    cid = message.chat.id
    text = message.text
    current_step = userStep.get(cid)

    # Обработка добавления слов
    if current_step == 'waiting_for_english':
        if text and len(text.strip()) > 0:
            userStep[cid] = {'english_word': text.strip()}
            bot.send_message(cid, "Введите русский перевод:")
        else:
            bot.send_message(cid, "Пожалуйста, введите корректное английское слово.")
        return

    elif isinstance(current_step, dict) and 'english_word' in current_step:
        english_word = current_step['english_word']
        russian_word = text.strip()

        if russian_word and len(russian_word) > 0:
            user = db.get_or_create_user(cid, message.from_user.username)

            # Проверяем, существует ли уже такое слово
            existing_words = db.get_words_by_user(cid)
            if any(w.english_word.lower() == english_word.lower() for w in existing_words):
                bot.send_message(cid, f"Слово '{english_word}' уже есть в вашем словаре!")
            else:
                db.add_word_to_user(user.id, english_word, russian_word)
                bot.send_message(cid, f"Слово '{english_word} - {russian_word}' добавлено!")

            userStep[cid] = 0
            create_cards(message)
        else:
            bot.send_message(cid, "Пожалуйста, введите корректный русский перевод.")
        return

    # Обработка ответов на карточки
    if isinstance(current_step, dict) and 'target_word' in current_step:
        target_word = current_step['target_word']
        translate_word = current_step['translate_word']

        # Проверяем ответ
        if text == target_word:
            # Правильный ответ
            hint = show_hint("✅ Отлично! Правильно!",
                             show_target(current_step))

            # Создаем клавиатуру для следующего действия
            markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
            buttons = [
                types.KeyboardButton(Command.NEXT),
                types.KeyboardButton(Command.ADD_WORD),
                types.KeyboardButton(Command.DELETE_WORD)
            ]
            markup.add(*buttons)

            bot.send_message(cid, hint, reply_markup=markup)

            # Очищаем состояние
            userStep[cid] = 0

        elif text in current_step.get('options', []):
            # Неправильный ответ, но один из вариантов
            markup = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
            buttons = []

            # Обновляем кнопки, помечая неправильный ответ
            for option in current_step['options']:
                if option == text:
                    buttons.append(types.KeyboardButton(option + ' ❌'))
                else:
                    buttons.append(types.KeyboardButton(option))

            buttons.append(types.KeyboardButton(Command.NEXT))
            buttons.append(types.KeyboardButton(Command.ADD_WORD))
            buttons.append(types.KeyboardButton(Command.DELETE_WORD))

            markup.add(*buttons)

            hint = show_hint("❌ Неправильно!",
                             f"Попробуй ещё раз вспомнить слово: 🇷🇺 {translate_word}")

            bot.send_message(cid, hint, reply_markup=markup)
        else:
            # Ответ не распознан
            bot.send_message(cid, "Пожалуйста, выберите один из предложенных вариантов.")
    else:
        # Если пользователь не в процессе обучения
        if text not in [Command.NEXT, Command.ADD_WORD, Command.DELETE_WORD, Command.CANCEL]:
            bot.send_message(cid, "Используйте /start или /cards, чтобы начать обучение!")


if __name__ == '__main__':
    print('Бот запущен...')
    bot.polling(none_stop=True)
