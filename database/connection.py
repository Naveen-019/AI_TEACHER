"""One shared connection to MySQL."""
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker
from config import settings

# URL.create copes with passwords containing characters such as @ or #
url = URL.create(
    "mysql+pymysql",
    username=settings.DB_USER,
    password=settings.DB_PASSWORD,
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    database=settings.DB_NAME,
    query={"charset": "utf8mb4"},  # needed for Telugu
)
engine = create_engine(url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
