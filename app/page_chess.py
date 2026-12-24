from fastapi import APIRouter, Request, Depends, HTTPException, Response
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from typing import List
from sqlmodel import Session, select
from app.models import Puzzle, get_session

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

#帳號密碼
from app.practice_db import get_practice_session, User, LoginSession
from pwdlib import PasswordHash
import hashlib
import secrets
import time

# ==============================================================================
# 全域遊戲狀態
# ==============================================================================
game_state = {
    "current_puzzle_id": None,
    "board": [[None for _ in range(6)] for _ in range(6)],
    "turn": "blue",
    "status": "playing", 
    "message": "請選擇一個謎題開始！",
    "solution_steps": [],     
    "current_step_index": 0   
}

passwordHasher = PasswordHash.recommended()
LOGIN_SECONDS = 60  # 1分鐘

# ==============================================================================
# 解析工具
# ==============================================================================
def parse_board_string(board_str: str):
    board = [[None for _ in range(6)] for _ in range(6)]
    for i, char in enumerate(board_str):
        if char == '.': continue
        r, c = i // 6, i % 6
        if char == 'B': board[r][c] = {"player": "blue", "type": "good"}
        elif char == 'R': board[r][c] = {"player": "blue", "type": "bad"}
        elif char == 'b': board[r][c] = {"player": "red", "type": "good"}
        elif char == 'r': board[r][c] = {"player": "red", "type": "bad"}
        elif char == 'u': board[r][c] = {"player": "red", "type": "unknown"}
    return board

def parse_solution_steps(solution_str: str):
    if solution_str == "no solution" or not solution_str:
        return []
    
    steps = solution_str.split("   ")
    parsed_steps = []
    
    for step in steps:
        parts = step.strip().split()
        if len(parts) >= 4:
            piece, pos, direction = parts[1], parts[2], parts[3]
            from_c = ord(pos[0]) - ord('a')
            from_r = 6 - int(pos[1])
            to_c, to_r = from_c, from_r
            if direction == 'up': to_r -= 1
            elif direction == 'down': to_r += 1
            elif direction == 'left': to_c -= 1
            elif direction == 'right': to_c += 1
                
            parsed_steps.append({
                "player": "blue" if piece.isupper() else "red",
                "from_row": from_r, "from_col": from_c,
                "to_row": to_r, "to_col": to_c
            })
    return parsed_steps

# ==============================================================================
# API 資料驗證模型
# ==============================================================================
class MovePayload(BaseModel):
    from_row: int
    from_col: int
    to_row: int
    to_col: int
    player: str

class RatePayload(BaseModel):
    puzzle_id: str
    rating: int


@router.get("/api/chess/puzzles")
async def get_all_puzzles(session: Session = Depends(get_session)):
    """提供前端動態產生下拉選單"""
    puzzles = session.exec(select(Puzzle)).all()
    return {"puzzles": [{"id": p.id, "title": f"謎題 #{p.id:03d}"} for p in puzzles]}

@router.post("/api/chess/load_puzzle/{puzzle_id}")
async def load_puzzle(puzzle_id: int, session: Session = Depends(get_session)):
    """從資料庫讀取謎題載入遊戲"""
    puzzle = session.get(Puzzle, puzzle_id)
    if not puzzle:
        return JSONResponse(status_code=404, content={"message": "找不到該謎題"})
    
    game_state["current_puzzle_id"] = str(puzzle_id)
    game_state["board"] = parse_board_string(puzzle.board_str)
    game_state["solution_steps"] = parse_solution_steps(puzzle.solution)
    game_state["current_step_index"] = 0
    
    if puzzle.solution == "no solution" or not game_state["solution_steps"]:
        game_state["status"] = "failed"
        game_state["message"] = "💀 警告：此局無解！"
    else:
        game_state["status"] = "playing"
        game_state["turn"] = game_state["solution_steps"][0]["player"]
        game_state["message"] = f"挑戰開始！ (需執行 {len(game_state['solution_steps'])} 步)"
        
    return {"message": "載入成功"}

@router.get("/api/chess/solution/{puzzle_id}")
async def get_solution(puzzle_id: int, session: Session = Depends(get_session)):
    puzzle = session.get(Puzzle, puzzle_id)
    if not puzzle:
        return JSONResponse(status_code=404, content={"message": "無此謎題"})
    return {"solution": puzzle.solution}

# (其餘原有的頁面渲染、移動、自動下棋、評分 API 保持不變)
@router.get("/chess", response_class=HTMLResponse)
async def get_chess_page(request: Request):
    return templates.TemplateResponse(request = request, name = "chess.html", context={"request": request})

@router.get("/api/chess/board")
async def get_board(player: str):
    visible_board = []
    for r in range(6):
        row_data = []
        for c in range(6):
            piece = game_state["board"][r][c]
            if piece is None:
                row_data.append(None)
            else:
                if piece["player"] == player or game_state["status"] != "playing":
                    row_data.append(piece)
                else:
                    row_data.append({"player": piece["player"], "type": "unknown"})
        visible_board.append(row_data)
    return {
        "board": visible_board, "turn": game_state["turn"],
        "status": game_state["status"], "message": game_state["message"],
        "puzzle_title": f"謎題 #{int(game_state['current_puzzle_id']):03d}" if game_state["current_puzzle_id"] else "未載入"
    }

@router.post("/api/chess/move")
async def move_piece(payload: MovePayload):
    if game_state["status"] != "playing":
        return JSONResponse(status_code=400, content={"message": "謎題已結束！"})
    if payload.player != game_state["turn"]:
        return JSONResponse(status_code=400, content={"message": "請等待對手動作！"})
        
    expected = game_state["solution_steps"][game_state["current_step_index"]]
    if (payload.from_row != expected["from_row"] or payload.from_col != expected["from_col"] or
        payload.to_row != expected["to_row"] or payload.to_col != expected["to_col"]):
        return JSONResponse(status_code=400, content={"message": "❌ 這步走錯了！再仔細想想最佳路徑！"})

    board = game_state["board"]
    piece = board[payload.from_row][payload.from_col]
    board[payload.from_row][payload.from_col] = None
    
    is_escaping = payload.to_col < 0 or payload.to_col > 5 or payload.to_row < 0 or payload.to_row > 5
    if not is_escaping:
        board[payload.to_row][payload.to_col] = piece

    game_state["current_step_index"] += 1
    
    if game_state["current_step_index"] >= len(game_state["solution_steps"]):
        game_state["status"] = "solved"
        game_state["message"] = "🎉 完美解開謎題！好鬼成功逃出生天！"
    else:
        game_state["turn"] = game_state["solution_steps"][game_state["current_step_index"]]["player"]
        game_state["message"] = "移動正確！等待敵方回應..."
    return {"status": "success"}

@router.post("/api/chess/auto_move")
async def auto_move():
    if game_state["status"] != "playing" or game_state["turn"] != "red":
        return {"status": "ignored"}
        
    expected = game_state["solution_steps"][game_state["current_step_index"]]
    board = game_state["board"]
    piece = board[expected["from_row"]][expected["from_col"]]
    board[expected["from_row"]][expected["from_col"]] = None
    board[expected["to_row"]][expected["to_col"]] = piece

    game_state["current_step_index"] += 1
    game_state["turn"] = "blue"
    game_state["message"] = "敵方已行動！輪到你了！"
    return {"status": "success"}

@router.post("/api/chess/rate")
async def rate_puzzle(payload: RatePayload):
    return {"message": "感謝您的評分！"}

#雜湊
def hash_token(token:str) -> str: 
    return hashlib.sha256(token.encode()).hexdigest()


class LoginData(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)

@router.post("/api/chess/login")
async def receive_login(data:LoginData, response: Response, session: Session = Depends(get_practice_session)):
    statement = select(User).where(
        User.username == data.username
    )
    
    user = session.exec(statement).first()
    
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="密碼有錯",
        )
    
    if not passwordHasher.verify(data.password, user.password):
        raise HTTPException(
            status_code=401,
            detail="帳號或密碼有誤",
        )
    
    #產生一個登入憑證
    token = secrets.token_urlsafe(32)
    # 4. 保存登入紀錄
    login_session = LoginSession(
        token_hash=hash_token(token),
        user_id=user.id,
        expires_at=int(time.time()) + LOGIN_SECONDS,
    )
    session.add(login_session)
    session.commit()
    # 5. 請瀏覽器保存 Cookie
    response.set_cookie(
        key="chess_session",
        value=token,
        max_age=LOGIN_SECONDS,
        httponly=True,
        secure=False,  # 本機 HTTP；正式 HTTPS 上線時改 True
        samesite="lax",
        path="/",
    )
    # hashed_password = passwordHasher.hash(data.password)
    
    # print(f"hashed過的密碼{hashed_password}")
    # print(f"密碼驗證: {passwordHasher.verify(data.password, hashed_password)}")
    
    # #建立用戶instance
    # new_user = User(username=data.username, password=hashed_password)
    
    # session.add(new_user)
    # session.commit()
    # session.refresh(new_user)
    
    return {
        "message" : "帳密驗證成功",
        "id" : user.id,
        "username" : user.username
    }
    
@router.get("/api/chess/me")
async def get_me(request:Request, session: Session = Depends(get_practice_session)):
    expired_sessions = session.exec(
        select(LoginSession).where(
            LoginSession.expires_at <= int(time.time())
        )
    ).all()
    for expired in expired_sessions:
        session.delete(expired)

    if expired_sessions:
        session.commit()
    
    token = request.cookies.get("chess_session")
    
    if not token:
        raise HTTPException(
            status_code=401,
            detail="沒有cookies"
        )
    
    login_session = session.get(LoginSession, hash_token(token))
    if not login_session:
        raise HTTPException(
            status_code=401,
            detail="登入已失效"
        )
    
    if login_session.expires_at <= int(time.time()):
        session.delete(login_session)
        session.commit()
        raise HTTPException(401, "登入已過期，請重新登入")
    
    # 4. 找到這份登入紀錄對應的使用者
    user = session.get(User, login_session.user_id)

    if user is None:
        raise HTTPException(401, "登入已失效")

    return {
        "id": user.id,
        "username": user.username,
    }


from typing import Literal


# ==========================================
# 個人檔案資料格式
# ==========================================

class ProfileEdit(BaseModel):
    account_id: int
    nickname: str = Field(max_length=24)
    bio: str = Field(max_length=200)
    avatar: Literal["blue", "red", "green", "purple"]


class PuzzleMark(BaseModel):
    account_id: int
    kind: Literal["favorites", "practiced"]
    checked: bool


# ==========================================
# 整理個人資料
# ==========================================

def profile_data(user: User):
    return {
        "id": user.id,
        "username": user.username,
        "nickname": user.nickname,
        "bio": user.bio,
        "avatar": user.avatar,
        "favorites": user.favorites,
        "practiced": user.practiced
    }


# ==========================================
# 取得個人資料
# ==========================================

@router.get("/api/chess/profile")
def get_profile(
    response: Response,
    me: dict = Depends(get_me),
    session: Session = Depends(get_practice_session)
):
    response.headers["Cache-Control"] = "no-store"

    user = session.get(User, me["id"])

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="找不到使用者"
        )

    return profile_data(user)


# ==========================================
# 修改個人資料
# ==========================================

@router.put("/api/chess/profile")
def update_profile(
    data: ProfileEdit,
    me: dict = Depends(get_me),
    session: Session = Depends(get_practice_session)
):
    if me["id"] != data.account_id:
        raise HTTPException(
            status_code=409,
            detail="登入帳號已變更"
        )

    user = session.get(User, me["id"])

    if user is None:
        raise HTTPException(404, "找不到使用者")

    user.nickname = data.nickname.strip()
    user.bio = data.bio.strip()
    user.avatar = data.avatar

    session.add(user)
    session.commit()
    session.refresh(user)

    return profile_data(user)


# ==========================================
# 收藏和練習紀錄
# ==========================================

@router.put("/api/chess/profile/puzzles/{puzzle_id}")
def mark_puzzle(
    puzzle_id: int,
    data: PuzzleMark,
    me: dict = Depends(get_me),
    session: Session = Depends(get_practice_session),
    puzzles: Session = Depends(get_session)
):
    if me["id"] != data.account_id:
        raise HTTPException(409, "登入帳號已變更")

    puzzle = puzzles.get(Puzzle, puzzle_id)

    if puzzle is None:
        raise HTTPException(404, "找不到謎題")

    user = session.get(User, me["id"])

    if user is None:
        raise HTTPException(404, "找不到使用者")

    ids = set(getattr(user, data.kind))

    if data.checked:
        ids.add(puzzle_id)
    else:
        ids.discard(puzzle_id)

    setattr(user, data.kind, sorted(ids))

    session.add(user)
    session.commit()
    session.refresh(user)

    return profile_data(user)