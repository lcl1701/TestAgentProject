"""
用户认证路由
包含注册、登录、获取用户信息、修改密码等接口
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.models.database import get_db
from app.models.user import (
    User,
    UserRegister,
    UserLogin,
    UserInfo,
    UserUpdate,
    PasswordChange,
    TokenResponse,
)
from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)):
    """
    用户注册
    注册成功后自动返回 Token，无需再次登录
    """
    # 检查用户名是否已存在
    result = await db.execute(
        select(User).where(
            or_(
                User.username == data.username,
                User.email == data.email if data.email else False,
            )
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        if existing.username == data.username:
            raise HTTPException(status_code=400, detail="用户名已存在")
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    # 创建用户
    user = User(
        username=data.username,
        hashed_password=hash_password(data.password),
        nickname=data.nickname or data.username,
        email=data.email,
        role="user",
    )
    db.add(user)
    await db.flush()  # 获取自增 ID
    await db.refresh(user)

    logger.info(f"新用户注册: {user.username} (ID: {user.id})")

    # 生成 Token
    token = create_access_token(data={"sub": user.username})

    return TokenResponse(
        access_token=token,
        user=UserInfo.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, db: AsyncSession = Depends(get_db)):
    """
    用户登录
    验证用户名密码，返回 JWT Token
    """
    # 查询用户
    result = await db.execute(select(User).where(User.username == data.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该账号已被禁用",
        )

    logger.info(f"用户登录: {user.username}")

    # 生成 Token
    token = create_access_token(data={"sub": user.username})

    return TokenResponse(
        access_token=token,
        user=UserInfo.model_validate(user),
    )


@router.get("/me", response_model=UserInfo)
async def get_me(current_user: User = Depends(get_current_user)):
    """
    获取当前登录用户信息
    需要 Authorization: Bearer <token>
    """
    return UserInfo.model_validate(current_user)


@router.put("/me", response_model=UserInfo)
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    更新当前用户信息
    """
    if data.nickname is not None:
        current_user.nickname = data.nickname
    if data.email is not None:
        # 检查邮箱是否已被使用
        result = await db.execute(
            select(User).where(User.email == data.email, User.id != current_user.id)
        )
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="邮箱已被其他用户使用")
        current_user.email = data.email
    if data.avatar is not None:
        current_user.avatar = data.avatar

    await db.flush()
    await db.refresh(current_user)
    logger.info(f"用户信息更新: {current_user.username}")

    return UserInfo.model_validate(current_user)


@router.post("/change-password")
async def change_password(
    data: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    修改密码
    """
    if not verify_password(data.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="旧密码不正确")

    current_user.hashed_password = hash_password(data.new_password)
    await db.flush()

    logger.info(f"用户修改密码: {current_user.username}")
    return {"message": "密码修改成功"}
