import jwt
import datetime
from django.conf import settings
from django.contrib.auth.models import User
from ninja.security import HttpBearer


class JWTAuth(HttpBearer):
    """
    Клас асинхронної автентифікації користувачів за допомогою JWT-токена.
    Перевіряє наявність та валідність токена в заголовку Authorization (Bearer <token>).
    """

    async def authenticate(self, request, token):
        """
        Декодує JWT-токен та асинхронно отримує об'єкт користувача з бази даних.
        """
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM]
            )
            user_id = payload.get("user_id")
            if user_id:
                return await User.objects.aget(id=user_id)
        except (jwt.PyJWTError, User.DoesNotExist):
            return None


def create_jwt_token(user: User) -> str:
    """
    Генерація нового JWT-токена для авторизованого користувача.

    Включає в корисне навантаження (payload):
    - user_id: ідентифікатор користувача
    - username: унікальне ім'я користувача
    - exp: час закінчення дії токена (налаштовується в settings.py)
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "user_id": user.id,
        "username": user.username,
        "exp": now + datetime.timedelta(minutes=settings.JWT_EXP_MINUTES)
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
