"""组长一次显式注册；各组员只维护各自 Router。"""

from contexts.admin_console.interface.router import router as admin_router
from contexts.learning_analytics.interface.router import router as analytics_router
from contexts.sales_assistant.interface.router import router as sales_router
from contexts.self_practice.interface.router import router as practice_router
from contexts.teaching_assistant.interface.router import router as teaching_router

BUSINESS_ROUTERS = {
    "practice": practice_router,
    "sales": sales_router,
    "teaching": teaching_router,
    "analytics": analytics_router,
    "admin": admin_router,
}
