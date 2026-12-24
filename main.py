from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
# 🔽 新增：引入設定生命週期需要的工具，以及 SQLModel
from contextlib import asynccontextmanager
from sqlmodel import SQLModel
from fastapi import Response

#從你的 models 引入資料庫引擎
from app.models import engine, Article, Chapter, Link, Portfolio, Puzzle, SiteConfig
#練習資料庫
from app.practice_db import practice_engine

from app.page_home import router as home_router
from app.page_portfolio import router as portfolio_router
from app.page_contact import router as contact_router
from app.link import router as link_router
from app.page_admin import router as admin_router
from app.page_article import router as article_router
from app.page_chess import router as chess_router
from app.api_upload import router as upload_router
#練習登入系統開發
from app.page_practice import router as page_practice

# ==========================================
# 設定 FastAPI 啟動與關閉時的動作 (Lifespan)
# ==========================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 正在初始化資料庫...")
    # 這行會去掃描 app.models 裡面的所有資料表，如果不存在就會自動建立！
    SQLModel.metadata.create_all(engine,
                                 tables=[
                                     Article.__table__,
                                     Link.__table__,
                                     Chapter.__table__,
                                     Portfolio.__table__,
                                     Puzzle.__table__,
                                     SiteConfig.__table__
                                 ]
                                 )
    print("✅ 資料庫初始化完成！")
    #新增練習的
    SQLModel.metadata.create_all(practice_engine)
    yield
    print("🛑 伺服器正在關閉...")

# 建立 FastAPI 實例，並綁定 lifespan
app = FastAPI(lifespan=lifespan)

# 靜態檔 (不變)
app.mount("/static", StaticFiles(directory="static"), name="static")

# 註冊路由 (不變)
app.include_router(home_router)
app.include_router(portfolio_router)
app.include_router(contact_router)
app.include_router(link_router)
app.include_router(admin_router)
app.include_router(article_router)
app.include_router(chess_router)
app.include_router(upload_router)
app.include_router(page_practice)


@app.get("/ads.txt", response_class=Response)
def get_ads_txt():
  content = "google.com, pub-9211706288846351, DIRECT, f08c47fec0942fa0"
  return Response(content=content, media_type="text/plain")
