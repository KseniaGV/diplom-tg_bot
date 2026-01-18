import sqlalchemy as sq
from sqlalchemy.orm import sessionmaker
from database import Users, Words, create_table
from config import DSN
import random

dsn = DSN
engine = sq.create_engine(DSN)

create_table(engine)

Session = sessionmaker(bind=engine)
session = Session()

def get_or_create_user(tg_id, username):
    # Пытаемся найти пользователя в базе данных
    user = session.query(Users).filter(Users.tg_id == tg_id).first()

    # Если пользователя нет, создаем его
    if not user:
        user = Users(tg_id=tg_id, username=username)
        session.add(user)
        session.commit() # Сохраняем изменения в базе данных
    return user

def add_word_to_user(user_id, english_word, russian_word, example):
    word = Words(english_word=english_word, russian_word=russian_word, example=example, user_id = user_id)
    session.add(word)
    session.commit()

def get_words_by_user(user_id):
  words = session.query(Words).filter(Words.user_id == user_id).all()
  return words

def delete_word_from_user(user_id, english_word):
    word = session.query(Words).filter(Words.user_id == user_id, Words.english_word == english_word).first()
    if word:
        session.delete(word)
        session.commit()
        return True
    return False

def get_random_word(user_id):

    words = session.query(Words).filter(Words.user_id == user_id).all()

    if not words:
        return None #У пользователя нет слов.
    random_word = random.choice(words)

    return random_word