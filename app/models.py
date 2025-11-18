from sqlalchemy import Column, Integer, String
from .database import Base

class DogRound(Base):
    __tablename__ = "dog_round"

    id = Column(Integer, primary_key=True, nullable=False)
    total_dogs = Column(Integer, default=0)
    last_dog = Column(String(255), nullable=True)


class User(Base):
    __tablename__ = "user"

    id = Column(Integer, primary_key=True, index=True)
    user_name = Column(String(225), unique=True)
    logins = Column(Integer, default=0)
    total_dogs = Column(Integer, default=0)