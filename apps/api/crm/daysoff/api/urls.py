from django.urls import path

from crm.daysoff.api import views

urlpatterns = [
    path("days-off", views.DaysOffView.as_view(), name="days-off"),
]
