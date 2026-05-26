from pydantic import BaseModel

# برای پست‌ها
class PostCreate(BaseModel):
    title: str
    content: str
    tags: list[str] = []


class Tag(BaseModel):
    id: int
    name: str


class PostAuthor(BaseModel):
    id: int
    username: str

class Post(BaseModel):
    id: int
    title: str
    content: str
    user_id: int
    author: PostAuthor
    tags: list[Tag] = []
    created_at: str

# برای کاربرها (جدید!)
class UserRegister(BaseModel):
    username: str
    password: str
    role: str = "user"  # پیش‌فرض user

class UserLogin(BaseModel):
    username: str
    password: str

class User(BaseModel):
    id: int
    username: str
    role: str
