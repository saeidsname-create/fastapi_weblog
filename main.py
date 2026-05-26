import secrets
from fastapi import FastAPI, HTTPException, Depends, Request, Response
from schemas import PostCreate, Post, UserRegister, UserLogin
from auth import hash_password, verify_password
from db import get_db, init_db

app = FastAPI()
sessions = {}

init_db()

# ========== APIهای کاربر ==========

@app.post("/register")
def register(user: UserRegister):
    """ثبت‌نام کاربر جدید"""
    conn = get_db()
    cursor = conn.cursor()

    username = user.username.strip()
    if not username or not user.password:
        conn.close()
        raise HTTPException(status_code=400, detail="نام کاربری و رمز عبور الزامی است")

    cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="این نام کاربری قبلاً ثبت شده")

    password_hash = hash_password(user.password)

    cursor.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username, password_hash, user.role)
    )
    conn.commit()
    conn.close()

    return {"message": "ثبت‌نام موفق!"}


@app.post("/login")
def login(user: UserLogin, response: Response):
    """لاگین و ذخیره کاربر در session"""
    conn = get_db()
    cursor = conn.cursor()
    
    # پیدا کردن کاربر
    cursor.execute("SELECT * FROM users WHERE username = ?", (user.username,))
    db_user = cursor.fetchone()
    conn.close()
    
    if not db_user:
        raise HTTPException(status_code=401, detail="نام کاربری یا رمز عبور اشتباهه")
    
    # بررسی رمز عبور
    if not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(status_code=401, detail="نام کاربری یا رمز عبور اشتباهه")
    
    session_id = secrets.token_hex(16)
    sessions[session_id] = {
        "id": db_user["id"],
        "username": db_user["username"],
        "role": db_user["role"]
    }
    response.set_cookie(key="session_id", value=session_id, httponly=True)
    
    return {"message": "لاگین موفق!"}


@app.post("/logout")
def logout(request: Request, response: Response):
    """خروج از حساب کاربری"""
    session_id = request.cookies.get("session_id")
    if session_id:
        sessions.pop(session_id, None)
    response.delete_cookie("session_id")
    return {"message": "خارج شدی!"}


# ========== Dependency برای بررسی session ==========

def get_current_user(request: Request):
    """بررسی می‌کنه کاربر لاگین کرده یا نه"""
    session_id = request.cookies.get("session_id")
    user = sessions.get(session_id)
    
    if not user:
        raise HTTPException(status_code=401, detail="اول لاگین کن!")
    
    return user  # شامل username و role


def require_admin(current_user: dict = Depends(get_current_user)):
    """فقط admin اجازه داره"""
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="فقط ادمین می‌تونه این کار رو بکنه!")
    return current_user


# ========== APIهای پست (با محافظت) ==========

@app.get("/posts", response_model=list[Post])
def get_posts():
    """همه پست‌ها (بدون نیاز به لاگین)"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            posts.*,
            users.username AS author_username
        FROM posts
        JOIN users ON users.id = posts.user_id
        ORDER BY posts.created_at DESC
    """)
    posts = cursor.fetchall()
    result = [format_post(cursor, post) for post in posts]
    conn.close()
    return result


@app.post("/posts", response_model=Post)
def create_post(post: PostCreate, current_user: dict = Depends(get_current_user)):
    """ساخت پست جدید (فقط کاربر لاگین شده)"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO posts (title, content, user_id) VALUES (?, ?, ?)",
        (post.title, post.content, current_user["id"])
    )
    conn.commit()
    post_id = cursor.lastrowid

    sync_post_tags(cursor, post_id, post.tags)
    conn.commit()
    
    cursor.execute("""
        SELECT
            posts.*,
            users.username AS author_username
        FROM posts
        JOIN users ON users.id = posts.user_id
        WHERE posts.id = ?
    """, (post_id,))
    new_post = cursor.fetchone()
    result = format_post(cursor, new_post)
    conn.close()
    
    return result


@app.delete("/posts/{post_id}")
def delete_post(post_id: int, current_user: dict = Depends(require_admin)):
    """حذف پست (فقط admin)"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    conn.commit()
    conn.close()
    
    return {"message": f"پست {post_id} حذف شد"}


def sync_post_tags(cursor, post_id: int, tag_names: list[str]):
    """tagهای post را با جدول واسط many-to-many sync می‌کند"""
    unique_names = {tag.strip().lower() for tag in tag_names if tag.strip()}

    for tag_name in unique_names:
        cursor.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (tag_name,))
        cursor.execute("SELECT id FROM tags WHERE name = ?", (tag_name,))
        tag = cursor.fetchone()
        cursor.execute(
            "INSERT OR IGNORE INTO post_tags (post_id, tag_id) VALUES (?, ?)",
            (post_id, tag["id"])
        )


def get_post_tags(cursor, post_id: int):
    """tagهای یک post را برمی‌گرداند"""
    cursor.execute("""
        SELECT tags.id, tags.name
        FROM tags
        JOIN post_tags ON post_tags.tag_id = tags.id
        WHERE post_tags.post_id = ?
        ORDER BY tags.name
    """, (post_id,))
    return [dict(tag) for tag in cursor.fetchall()]


def format_post(cursor, post):
    """post دیتابیس را به response relational تبدیل می‌کند"""
    return {
        "id": post["id"],
        "title": post["title"],
        "content": post["content"],
        "user_id": post["user_id"],
        "author": {
            "id": post["user_id"],
            "username": post["author_username"],
        },
        "tags": get_post_tags(cursor, post["id"]),
        "created_at": post["created_at"],
    }
