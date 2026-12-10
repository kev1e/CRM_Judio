from django.urls import path

from crm.sales.api import views

urlpatterns = [
    path("sales-stats", views.SalesDashboardView.as_view(), name="sales-stats"),
    path("sales-stats/refresh", views.SalesRefreshView.as_view(), name="sales-stats-refresh"),
]
