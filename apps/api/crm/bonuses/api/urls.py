from django.urls import path

from crm.bonuses.api import views

urlpatterns = [
    path("bonuses", views.BonusCollectionView.as_view(), name="bonuses"),
    path("bonuses/viewers", views.BonusViewersView.as_view(), name="bonus-viewers"),
    path("bonuses/viewers/<uuid:user_id>", views.BonusViewerView.as_view(), name="bonus-viewer"),
    path("bonuses/<uuid:bonus_id>", views.BonusView.as_view(), name="bonus"),
]
