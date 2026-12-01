from django.urls import path

from crm.bonuses.api import views

urlpatterns = [
    path("bonuses", views.BonusCollectionView.as_view(), name="bonuses"),
]
