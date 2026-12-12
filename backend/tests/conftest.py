"""Fixture dùng chung cho các kiểm thử cần PostgreSQL thật (pgvector, SKIP LOCKED).

Cần biến môi trường TEST_DATABASE_URL trỏ tới một database RIÊNG cho kiểm thử
(dữ liệu trong đó bị xoá sạch). Không có thì các kiểm thử dùng fixture `db` bị bỏ qua.
"""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.base import Base

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def session_factory():
    if not TEST_DATABASE_URL:
        pytest.skip("cần TEST_DATABASE_URL (PostgreSQL + pgvector)")
    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield sessionmaker(engine, expire_on_commit=False)
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    with session_factory() as session:
        yield session
        session.rollback()
        session.execute(text("TRUNCATE knowledge_bases, documents, chunks CASCADE"))
        session.commit()
