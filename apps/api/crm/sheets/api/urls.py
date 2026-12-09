from django.urls import path

from crm.sheets.api import views

urlpatterns = [
    path("sheets", views.SheetCollectionView.as_view(), name="sheets"),
    path("sheets/<uuid:sheet_id>", views.SheetView.as_view(), name="sheet"),
]
