from django.urls import path

from . import views

urlpatterns = [
    path("transactions/", views.DealListCreateView.as_view(), name="deal-list"),
    path("transactions/rules/", views.RulesView.as_view(), name="deal-rules"),
    path("transactions/summary/", views.SummaryView.as_view(), name="deal-summary"),
    path("transactions/invite/<str:token>/", views.InvitationView.as_view(), name="deal-invite"),
    path("transactions/invite/<str:token>/accept/", views.InvitationAcceptView.as_view(), name="deal-invite-accept"),
    path("transactions/invite/<str:token>/decline/", views.InvitationDeclineView.as_view(), name="deal-invite-decline"),
    path("transactions/<str:reference>/", views.DealDetailView.as_view(), name="deal-detail"),
    path("transactions/<str:reference>/cancel/", views.DealCancelView.as_view(), name="deal-cancel"),
]
