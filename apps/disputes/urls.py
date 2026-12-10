from django.urls import path

from . import views

urlpatterns = [
    path("disputes/", views.DisputeListCreateView.as_view(), name="dispute-list"),
    path("disputes/options/", views.OptionsView.as_view(), name="dispute-options"),
    path("disputes/<str:reference>/", views.DisputeDetailView.as_view(), name="dispute-detail"),
    path("disputes/<str:reference>/messages/", views.DisputeMessageView.as_view(), name="dispute-messages"),
]
