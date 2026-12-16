from django.urls import path

from crm.adsearch.api import views

urlpatterns = [
    path("ad-search/import", views.AdImportView.as_view(), name="ad-search-import"),
    path("ad-search/search", views.AdSearchView.as_view(), name="ad-search"),
    path(
        "ad-search/search/<uuid:job_id>/results",
        views.AdResultListView.as_view(),
        name="ad-search-results",
    ),
    path(
        "ad-search/search/<uuid:job_id>/date-outcomes",
        views.AdDateOutcomeListView.as_view(),
        name="ad-search-date-outcomes",
    ),
    path(
        "ad-search/results/<int:result_id>", views.AdResultView.as_view(), name="ad-search-result"
    ),
    path(
        "ad-search/search/<uuid:job_id>/<str:action>",
        views.AdSearchActionView.as_view(),
        name="ad-search-action",
    ),
    path("ad-search/channels", views.AdChannelCollectionView.as_view(), name="ad-search-channels"),
    path(
        "ad-search/channels/<uuid:channel_id>",
        views.AdChannelView.as_view(),
        name="ad-search-channel",
    ),
    path(
        "ad-search/channels/<uuid:channel_id>/dates",
        views.AdChannelDatesView.as_view(),
        name="ad-search-dates",
    ),
    path(
        "ad-search/channels/<uuid:channel_id>/dates/<str:day>",
        views.AdChannelDateView.as_view(),
        name="ad-search-date",
    ),
]
