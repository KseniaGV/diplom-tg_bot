import sqlalchemy as sq
from sqlalchemy.orm import sessionmaker, relationship, declarative_base
from config import DSN
import random
import sys
from datetime import datetime

Base = declarative_base()


# Модели БД
class Users(Base):
    __tablename__ = 'users'
    id = sq.Column(sq.Integer, primary_key=True)
    tg_id = sq.Column(sq.BigInteger, unique=True, nullable=False)
    username = sq.Column(sq.String(50))

    words = relationship("Words", secondary="user_words", back_populates="users",)
    user_word_associations = relationship("U_W", back_populates="user")


class Words(Base):
    __tablename__ = "words"
    id = sq.Column(sq.Integer, primary_key=True)
    russian_word = sq.Column(sq.String, nullable=False)
    english_word = sq.Column(sq.String, nullable=False)
    user_id = sq.Column(sq.Integer, sq.ForeignKey('users.id'), nullable=False)

    users = relationship("Users", secondary="user_words",back_populates="words")
    word_user_associations = relationship("U_W", back_populates="word")



class U_W(Base):
    __tablename__ = "user_words"
    id = sq.Column(sq.Integer, primary_key=True)
    user_id = sq.Column(sq.Integer, sq.ForeignKey('users.id'), nullable=False)
    word_id = sq.Column(sq.Integer, sq.ForeignKey('words.id'), nullable=False)
    added_at = sq.Column(sq.DateTime, default=datetime.now())

    __table_args__ = (sq.UniqueConstraint('user_id', 'word_id', name='_user_word_uc'),)

    user = relationship("Users", back_populates="user_word_associations")
    word = relationship("Words", back_populates="word_user_associations")

def create_tables():
    """Создает таблицы в базе данных"""
    try:
        Base.metadata.create_all(engine)
        print("Таблицы успешно созданы")
    except Exception as e:
        print(f"Ошибка при создании таблиц: {e}")
        sys.exit(1)


# Создаем engine и сессию
engine = sq.create_engine(DSN)
create_tables()  # Создаем таблицы один раз
Session = sessionmaker(bind=engine)
session = Session()


def get_or_create_user(tg_id, username):
    """Получает или создает пользователя"""
    try:
        user = session.query(Users).filter(Users.tg_id == tg_id).first()

        if not user:
            user = Users(tg_id=tg_id, username=username)
            session.add(user)
            session.commit()
            print(f"Создан новый пользователь: {username} (tg_id: {tg_id})")
        else:
            # Обновляем username если изменился
            if user.username != username:
                user.username = username
                session.commit()

        return user
    except Exception as e:
        session.rollback()
        print(f"Ошибка при работе с пользователем: {e}")
        return None


def add_word_to_user(user_id, english_word, russian_word):
    """Добавляет слово для пользователя"""
    try:
        # Проверяем, существует ли уже такое слово у пользователя
        existing_word = session.query(Words).filter(
            Words.user_id == user_id,
            sq.func.lower(Words.english_word) == english_word.lower()
        ).first()

        if existing_word:
            print(f"Слово '{english_word}' уже существует у пользователя")
            return False

        word = Words(
            english_word=english_word.strip(),
            russian_word=russian_word.strip(),
            user_id=user_id
        )
        session.add(word)
        session.commit()
        print(f"Добавлено слово: {english_word} - {russian_word}")
        return True
    except Exception as e:
        session.rollback()
        print(f"Ошибка при добавлении слова: {e}")
        return False


def get_words_by_user(tg_id):
    """Получает все слова пользователя по tg_id"""
    try:
        user = session.query(Users).filter(Users.tg_id == tg_id).first()
        if not user:
            return []

        # Используем промежуточную таблицу для получения слов пользователя
        words = session.query(Words).join(U_W).filter(
            U_W.user_id == user.id
        ).all()

        return words
    except Exception as e:
        print(f"Ошибка при получении слов: {e}")
        return []


def delete_word_from_user(tg_id, english_word):
    """Удаляет слово у пользователя"""
    try:
        user = session.query(Users).filter(Users.tg_id == tg_id).first()
        if not user:
            return False, 0

        # Ищем слово
        word = session.query(Words).filter(
            sq.func.lower(Words.english_word) == english_word.lower()
        ).first()

        if not word:
            print(f"Слово '{english_word}' не найдено в базе")
            word_count = count_user_words_by_id(user.id)
            return False, word_count

        # Ищем связь между пользователем и словом
        association = session.query(U_W).filter(
            U_W.user_id == user.id,
            U_W.word_id == word.id
        ).first()

        if not association:
            print(f"У пользователя нет слова '{english_word}'")
            word_count = count_user_words_by_id(user.id)
            return False, word_count

        # Удаляем связь
        session.delete(association)

        # Проверяем, используется ли слово другими пользователями
        other_associations = session.query(U_W).filter(
            U_W.word_id == word.id
        ).count()

        # Если слово больше никому не принадлежит, удаляем его из базы
        if other_associations == 0:
            session.delete(word)
            print(f"Слово '{english_word}' полностью удалено из базы")
        else:
            print(f"Слово '{english_word}' удалено у пользователя, но остается в базе")

        session.commit()

        # Получаем новое количество слов пользователя
        word_count = count_user_words_by_id(user.id)
        return True, word_count

    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении слова: {e}")
        return False, 0


def count_user_words_by_id(user_id):
    """Считает количество слов у пользователя по ID"""
    try:
        count = session.query(U_W).filter(U_W.user_id == user_id).count()
        return count
    except Exception as e:
        print(f"Ошибка при подсчете слов по ID: {e}")
        return 0


def get_all_users():
    """Получает всех пользователей (для администрирования)"""
    try:
        users = session.query(Users).all()
        return users
    except Exception as e:
        print(f"Ошибка при получении пользователей: {e}")
        return []


def delete_user(tg_id):
    """Удаляет пользователя и все его слова"""
    try:
        user = session.query(Users).filter(Users.tg_id == tg_id).first()
        if user:
            session.delete(user)
            session.commit()
            print(f"Удален пользователь: {user.username}")
            return True
        return False
    except Exception as e:
        session.rollback()
        print(f"Ошибка при удалении пользователя: {e}")
        return False

def get_random_word_by_user(tg_id):
    """Получает случайное слово пользователя"""
    try:
        words = get_words_by_user(tg_id)
        if not words:
            return None

        return random.choice(words)
    except Exception as e:
        print(f"Ошибка при получении случайного слова: {e}")
        return None
# Закрытие сессии при завершении
import atexit


@atexit.register
def close_session():
    session.close()
    print("Сессия базы данных закрыта")


# Для тестирования базы данных
if __name__ == "__main__":
    # Тестируем соединение
    print("Тестирование базы данных...")

    # Создаем тестового пользователя
    test_user = get_or_create_user(123456789, "test_user")

    if test_user:
        print(f"Пользователь создан: {test_user.username}")

        # Добавляем тестовые слова
        add_word_to_user(test_user.id, "hello", "привет")
        add_word_to_user(test_user.id, "world", "мир")

        # Получаем слова
        words = get_words_by_user(123456789)
        print(f"У пользователя {len(words)} слов:")
        for word in words:
            print(f"  {word.english_word} - {word.russian_word}")


        # Получаем случайное слово
        random_word = get_random_word_by_user(123456789)
        if random_word:
            print(f"Случайное слово: {random_word.english_word} - {random_word.russian_word}")