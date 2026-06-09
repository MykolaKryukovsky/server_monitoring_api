from typing import List, Optional
from datetime import datetime, timezone
from django.shortcuts import get_object_or_404
from django.core.cache import cache
from ninja import Router
from ninja.errors import HttpError
import logging

from .models import Server, ServerMetric, MetricAlert
from .schemas import (
    AuthRequest, TokenResponse, ServerCreateSchema, ServerOutSchema,
    MetricCreateSchema, MetricOutSchema, AlertOutSchema
)
from .auth import JWTAuth, create_jwt_token
from django.contrib.auth import authenticate
from django.contrib.auth.models import User


auth_router = Router(tags=["Автентифікація"])
monitor_router = Router(tags=["Моніторинг серверів та Метрики"])


logger = logging.getLogger('monitoring')


@auth_router.post("/register", response={201: dict, 400: dict})
async def register(request, data: AuthRequest):
    """
    Реєстрація нового користувача в системі моніторингу.
    """
    if await User.objects.filter(username=data.username).aexists():
        logger.warning(f"Спроба реєстрації дубліката акаунта: {data.username}")
        return 400, {"detail": "Користувач із таким іменем вже існує"}

    await User.objects.acreate_user(username=data.username, password=data.password)
    logger.info(f"Успішно зареєстровано нового користувача: {data.username}")
    return 201, {"detail": "Реєстрація пройшла успішно"}


@auth_router.post("/login", response={200: TokenResponse, 401: dict})
def login(request, data: AuthRequest):
    """
    Автентифікація користувача та видача інфраструктурного JWT-токена.
    """
    user = authenticate(username=data.username, password=data.password)
    if not user:
        logger.warning(f"Невдала спроба входу для користувача: {data.username}")
        return 401, {"detail": "Неправильне ім'я користувача або пароль"}

    token = create_jwt_token(user)
    logger.info(f"Користувач {data.username} успішно авторизований, токен видано")
    return 200, {"access_token": token}


@monitor_router.post("/servers", response={201: ServerOutSchema}, auth=JWTAuth())
async def create_server(request, payload: ServerCreateSchema):
    """
    Реєстрація нового фізичного або віртуального сервера в системі.
    """
    server = await Server.objects.acreate(
        name=payload.name,
        ip_address=payload.ip_address,
        owner=request.auth
    )
    logger.info(f"Користувач {request.auth.username} зареєстрував сервер: {server.name} ({server.ip_address})")
    return 201, server


@monitor_router.get("/servers", response=List[ServerOutSchema], auth=JWTAuth())
async def list_servers(request):
    """
    Отримання списку всіх серверів, які належать поточному авторизованому користувачу.
    """
    servers = Server.objects.filter(owner=request.auth)
    return [s async for s in servers.aiter()]


@monitor_router.get("/servers/{server_id}", response={200: ServerOutSchema, 404: dict}, auth=JWTAuth())
async def get_server(request, server_id: int):
    """
    Отримання детальної інформації про конкретний сервер за його ID.
    """
    try:
        server = await Server.objects.aget(id=server_id, owner=request.auth)
        return 200, server
    except Server.DoesNotExist:
        logger.warning(f"Запит неіснуючого сервера ID {server_id} користувачем {request.auth.username}")
        return 404, {"detail": "Сервер не знайдено або у вас немає прав на його перегляд"}


@monitor_router.delete("/servers/{server_id}", response={204: None, 404: dict}, auth=JWTAuth())
async def delete_server(request, server_id: int):
    """
    Видалення сервера з панелі моніторингу та очищення його Live-статусу в Redis.
    """
    try:
        server = await Server.objects.aget(id=server_id, owner=request.auth)
        await server.adelete()
        await cache.adelete(f"live_status_{server_id}")
        logger.info(f"Сервер {server.name} (ID: {server_id}) успішно видалено користувачем {request.auth.username}")
        return 204, None
    except Server.DoesNotExist:
        return 404, {"detail": "Сервер не знайдено"}


@monitor_router.post("/servers/{server_id}/metrics", response={201: dict, 404: dict})
async def report_metrics(request, server_id: int, payload: MetricCreateSchema):
    """
    Прийом метрик від зовнішніх фонових агентів.
    Аналізує навантаження CPU, RAM, DISK та автоматично генерує інциденти (алерти) у разі перевантаження.
    """
    try:
        server = await Server.objects.aget(id=server_id)
    except Server.DoesNotExist:
        logger.error(f"Агент надіслав метрики для незареєстрованого сервера ID: {server_id}")
        return 404, {"detail": "Цей сервер не зареєстрований у системі"}

    logger.info(
        f"Метрики прийнято від '{server.name}' (ID: {server_id}) -> "
        f"CPU: {payload.cpu_usage}% | RAM: {payload.ram_usage}% | DISK: {payload.disk_usage}%"
    )

    await ServerMetric.objects.acreate(
        server=server,
        cpu_usage=payload.cpu_usage,
        ram_usage=payload.ram_usage,
        disk_usage=payload.disk_usage
    )

    CRITICAL_LIMIT = 90.0
    is_danger = False

    if payload.cpu_usage >= CRITICAL_LIMIT:
        is_danger = True
        await MetricAlert.objects.acreate(
            server=server,
            metric_type="CPU",
            value=payload.cpu_usage,
            message=f"Критичне завантаження процесора: {payload.cpu_usage}%!"
        )
        logger.warning(f"🚨 АЛЕРТ на '{server.name}' (ID: {server_id}): CPU навантаження {payload.cpu_usage}%")

    if payload.ram_usage >= CRITICAL_LIMIT:
        is_danger = True
        await MetricAlert.objects.acreate(
            server=server,
            metric_type="RAM",
            value=payload.ram_usage,
            message=f"Критичний дефіцит оперативної пам'яті: {payload.ram_usage}%!"
        )
        logger.warning(f"🚨 АЛЕРТ на '{server.name}' (ID: {server_id}): RAM навантаження {payload.ram_usage}%")

    if payload.disk_usage >= CRITICAL_LIMIT:
        is_danger = True
        await MetricAlert.objects.acreate(
            server=server,
            metric_type="DISK",
            value=payload.disk_usage,
            message=f"Критичне заповнення дискового простору: {payload.disk_usage}%!"
        )
        logger.warning(f"🚨 АЛЕРТ на '{server.name}' (ID: {server_id}): DISK навантаження {payload.disk_usage}%")

    new_status = "danger" if is_danger else "active"

    if server.status != new_status:
        server.status = new_status
        await server.asave()
        logger.info(f"Статус сервера '{server.name}' (ID: {server_id}) змінився на [{new_status.upper()}]")

    live_data = {
        "server_name": server.name,
        "ip_address": server.ip_address,
        "status": new_status,
        "cpu": payload.cpu_usage,
        "ram": payload.ram_usage,
        "disk": payload.disk_usage,
        "last_update": datetime.now(timezone.utc).isoformat()
    }
    await cache.aset(f"live_status_{server_id}", live_data, timeout=300)

    return 201, {"message": "Метрики успішно прийнято та оброблено"}


@monitor_router.get("/servers/{server_id}/metrics", response={200: List[MetricOutSchema], 404: dict}, auth=JWTAuth())
async def get_metrics_history(request, server_id: int, limit: int = 50):
    """
    Отримання історичних логів зміни метрик сервера за певний період (для побудови графіків).
    """
    try:
        server = await Server.objects.aget(id=server_id, owner=request.auth)
        metrics = ServerMetric.objects.filter(server=server).order_by('-timestamp')[:limit]
        return 200, [m async for m in metrics.aiter()]
    except Server.DoesNotExist:
        return 404, {"detail": "Сервер не знайдено"}


@monitor_router.get("/servers/{server_id}/alerts", response={200: List[AlertOutSchema], 404: dict}, auth=JWTAuth())
async def get_server_alerts(request, server_id: int):
    """
    Перегляд списку всіх зафіксованих критичних інцидентів (алертів) для обраного сервера.
    """
    try:
        server = await Server.objects.aget(id=server_id, owner=request.auth)
        alerts = MetricAlert.objects.filter(server=server)
        return 200, [a async for a in alerts.aiter()]
    except Server.DoesNotExist:
        return 404, {"detail": "Сервер не знайдено"}


@monitor_router.get("/servers/{server_id}/live", response={200: dict, 404: dict}, auth=JWTAuth())
async def get_live_dashboard(request, server_id: int):
    """
    Отримання миттєвого поточного стану сервера для Live-дашборда з Redis (минаючи важкі запити до СУБД).
    """
    live_status = await cache.aget(f"live_status_{server_id}")
    if live_status:
        return 200, {"source": "cache_redis", "data": live_status}

    try:
        server = await Server.objects.aget(id=server_id, owner=request.auth)
        latest_metric = await ServerMetric.objects.filter(server=server).afirst()

        data = {
            "server_name": server.name,
            "ip_address": server.ip_address,
            "status": server.status,
            "cpu": latest_metric.cpu_usage if latest_metric else None,
            "ram": latest_metric.ram_usage if latest_metric else None,
            "disk": latest_metric.disk_usage if latest_metric else None,
            "last_update": latest_metric.timestamp.isoformat() if latest_metric else None
        }
        return 200, {"source": "database_postgres", "data": data}
    except Server.DoesNotExist:
        return 404, {"detail": "Сервер не знайдено"}
