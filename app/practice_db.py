from sqlmodel import create_engine, Session, SQLModel, Field
from sqlalchemy import Column, JSON
from pydantic import BaseModel

practice_engine = create_engine(
    "sqlite:///practice.db",
    connect_args={"check_same_thread": False}
)

def get_practice_session():
    with Session(practice_engine) as session:
        yield session


class PracticeUser(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str
    password: str


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str
    password: str

    # 個人檔案
    nickname: str = Field(default="")
    bio: str = Field(default="")
    avatar: str = Field(default="blue")

    # 收藏的謎題
    favorites: list[int] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False, server_default="[]")
    )

    # 已練習的謎題
    practiced: list[int] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False, server_default="[]")
    )


class LoginSession(SQLModel, table=True):
    token_hash: str = Field(primary_key=True)
    user_id: int = Field(index=True)
    expires_at: int