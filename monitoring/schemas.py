from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional


class AuthRequest(BaseModel):
    """
    Схема для запиту автентифікації або реєстрації користувача.
    """
    username: str = Field(..., description="Унікальне ім'я користувача (логін)")
    password: str = Field(..., description="Пароль користувача для доступу до системи")


class TokenResponse(BaseModel):
    """
    Схема відповіді з успішно згенерованим токеном доступу.
    """
    access_token: str = Field(..., description="JWT-токен доступу для авторизації захищених ендпоінтів")


class ServerCreateSchema(BaseModel):
    """
    Схема для створення (реєстрації) нового сервера в системі.
    """
    name: str = Field(..., description="Назва сервера (наприклад, Production-DB-01)")
    ip_address: str = Field(..., description="IP-адреса сервера (IPv4 або IPv6)")


class ServerOutSchema(BaseModel):
    """
    Схема для виведення повної інформації про зареєстрований сервер.
    """
    id: int = Field(..., description="Унікальний ідентифікатор сервера в базі даних")
    name: str = Field(..., description="Назва сервера")
    ip_address: str = Field(..., description="IP-адреса сервера")
    status: str = Field(..., description="Поточний статус сервера (active, danger, offline)")
    created_at: datetime = Field(..., description="Дата та час реєстрації сервера в системі")

    class Config:
        from_attributes = True


class MetricCreateSchema(BaseModel):
    """
    Схема для передачі поточних метрик від фонового агента сервера.
    """
    cpu_usage: float = Field(..., ge=0, le=100, description="Завантаження процесора у відсотках (від 0 до 100)")
    ram_usage: float = Field(..., ge=0, le=100, description="Використання оперативної пам'яті у відсотках (від 0 до 100)")
    disk_usage: float = Field(..., ge=0, le=100, description="Заповнення дискового простору у відсотках (від 0 до 100)")


class MetricOutSchema(BaseModel):
    """
    Схема для виведення історичних логів метрик сервера.
    """
    id: int = Field(..., description="Унікальний ідентифікатор запису метрики")
    cpu_usage: float = Field(..., description="Завантаження процесора (%)")
    ram_usage: float = Field(..., description="Використання оперативної пам'яті (%)")
    disk_usage: float = Field(..., description="Заповнення дискового простору (%)")
    timestamp: datetime = Field(..., description="Дата та час фіксації метрик")

    class Config:
        from_attributes = True


class AlertOutSchema(BaseModel):
    """
    Схема для виведення інформації про критичні інциденти (алерти).
    """
    id: int = Field(..., description="Унікальний ідентифікатор запису інциденту")
    metric_type: str = Field(..., description="Тип метрики, яка викликала збій (CPU, RAM, DISK)")
    value: float = Field(..., description="Зафіксоване критичне значення метрики")
    message: str = Field(..., description="Детальний текст попередження")
    created_at: datetime = Field(..., description="Дата та час виникнення критичного навантаження")

    class Config:
        from_attributes = True
