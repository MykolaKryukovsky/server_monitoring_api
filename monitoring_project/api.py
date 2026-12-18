from ninja import NinjaAPI


api = NinjaAPI(
    title="Infrastructure Server Monitoring API",
    version="1.3.0"
)

api.add_router("/auth", "monitoring.router.auth_router")
api.add_router("/monitoring", "monitoring.router.monitor_router")
