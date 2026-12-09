from fastapi import APIRouter

from app.api.deps import CurrentUser, DashboardServiceDep, SettingsDep
from app.schemas.dashboard import DashboardStats, SystemInfo
from app.services.dashboard_service import system_info

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(user: CurrentUser, svc: DashboardServiceDep):
    return svc.stats(user)


@router.get("/system/info", response_model=SystemInfo)
def get_system_info(_: CurrentUser, settings: SettingsDep):
    """Non-secret configuration (models, limits). Never includes keys."""
    return system_info(settings)
