from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

#練習
from app.practice_db import get_practice_session, PracticeUser
from sqlmodel import Session, select
from pwdlib import PasswordHash
import time

# 提供練習頁面
@router.get("/practice/login", response_class=HTMLResponse)
async def practice_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="practice_login.html",
        context={}
    )

class PracticeLoginData(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


@router.post("/api/practice/login")
def receive_login(
    data: PracticeLoginData,
    session: Session = Depends(get_practice_session)
):
    #加密
    password_hasher = PasswordHash.recommended()
    password = data.password
    hash_1 = password_hasher.hash(password)
    hash_2 = password_hasher.hash(password)

    print("第一次：", hash_1)
    print("第二次：", hash_2)
    print("驗證" +str( password_hasher.verify(password, hash_1)))
    
    # 1. 建立一筆資料物件
    new_user = PracticeUser(username=data.username, password=hash_1)
    
    from sqlalchemy import inspect
    bind = session.get_bind()

    print("實際資料庫：", bind.url)
    print(
        "資料表欄位：",
        [column["name"] for column in inspect(bind).get_columns("practiceuser")]
    )
    # 2. 把物件加入 session，準備寫入
    session.add(new_user)

    # 3. 提交交易，確認儲存到資料庫
    session.commit()

    # 4. 重新讀取資料，取得資料庫產生的 ID 等欄位
    session.refresh(new_user)

    return {
        "message": "練習資料已儲存，這不代表登入成功",
        "id": new_user.id,
        "username": new_user.username
    }
    
import subprocess
#api router using c++ solve user request
class InputData(BaseModel):
    board: str
    enemyblue: int
    max_move: int

from fastapi import Response

@router.post("/api/cpp")
def solve(data: InputData, response: Response):

    start = time.perf_counter()
    result = subprocess.run(
        ["./GeisterEndgamePuzzle.exe", "GetSol", data.board, str(data.enemyblue), str(data.max_move), "redwall"],
        input=f"{str(data.enemyblue)} {str(data.max_move)}",
        capture_output=True,
        text=True,
        timeout=10,
        check=True
    )

    cpp_time = (time.perf_counter() - start) * 1000

    response.headers["X-CPP-Time"] = f"{cpp_time:.4f}"
    return {"result": result.stdout.strip()}
    