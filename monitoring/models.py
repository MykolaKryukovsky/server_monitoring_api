from django.db import models
from django.contrib.auth.models import User


class Server(models.Model):
    """
    Модель для представлення фізичного або віртуального сервера, що знаходиться під моніторингом.
    """
    STATUS_CHOICES = [
        ('active', 'Активний'),
        ('danger', 'Критичне навантаження'),
        ('offline', 'Не відповідає'),
    ]
    name = models.CharField(
        max_length=100,
        verbose_name="Назва сервера",
        help_text="Унікальне ім'я для ідентифікації сервера (наприклад, Production-DB-01)"
    )
    ip_address = models.GenericIPAddressField(
        unique=True,
        verbose_name="IP-адреса",
        help_text="IPv4 або IPv6 адреса хоста"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active',
        verbose_name="Поточний статус"
    )
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="servers",
        verbose_name="Власник сервера",
        help_text="Користувач системи, якому належить цей сервер"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Дата створення"
    )

    class Meta:
        verbose_name = "Сервер"
        verbose_name_plural = "Сервери"

    def __str__(self):
        return f"{self.name} ({self.ip_address}) - {self.get_status_display()}"


class ServerMetric(models.Model):
    """
    Модель для збереження історичних логів телеметрії (процесор, пам'ять, диск), що надходять від агентів.
    """
    server = models.ForeignKey(
        Server,
        on_delete=models.CASCADE,
        related_name="metrics",
        verbose_name="Сервер"
    )
    cpu_usage = models.FloatField(
        verbose_name="Завантаження CPU (%)",
        help_text="Поточне навантаження на процесор у відсотках"
    )
    ram_usage = models.FloatField(
        verbose_name="Використання RAM (%)",
        help_text="Поточне використання оперативної пам'яті у відсотках"
    )
    disk_usage = models.FloatField(
        verbose_name="Заповнення диска (%)",
        help_text="Поточний відсоток заповнення дискового простору"
    )
    timestamp = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Час фіксації"
    )

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "Метрика сервера"
        verbose_name_plural = "Метрики серверів"

    def __str__(self):
        return f"Метрики {self.server.name} від {self.timestamp.strftime('%d.%m.%Y %H:%M:%S')}"


class MetricAlert(models.Model):
    """
    Модель для реєстрації інцидентів (алертів) у разі перевищення критичних порогів навантаження.
    """
    server = models.ForeignKey(
        Server,
        on_delete=models.CASCADE,
        related_name="alerts",
        verbose_name="Сервер"
    )
    metric_type = models.CharField(
        max_length=20,
        verbose_name="Тип метрики",
        help_text="Компонент, що викликав збій (CPU, RAM або DISK)"
    )
    value = models.FloatField(
        verbose_name="Критичне значення",
        help_text="Зафіксований відсоток навантаження"
    )
    message = models.TextField(
        verbose_name="Текст попередження"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Час виникнення"
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Сповіщення про збій"
        verbose_name_plural = "Сповіщення про збої"

    def __str__(self):
        return f"⚠️ {self.metric_type} алерт на {self.server.name} ({self.value}%)"
