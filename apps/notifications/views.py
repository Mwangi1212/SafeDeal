"""Notifications API. People only ever see their own.

  GET  /api/notifications/                 newest first (?unread=1 for unread only)
  GET  /api/notifications/unread-count/    { "unread": 3 } for the sidebar badge
  POST /api/notifications/<id>/read/       mark one as read
  POST /api/notifications/read-all/        mark everything as read
"""
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(ListAPIView):
    serializer_class = NotificationSerializer

    def get_queryset(self):
        items = Notification.objects.filter(user=self.request.user)
        if self.request.query_params.get("unread") in {"1", "true"}:
            items = items.filter(read_at__isnull=True)
        return items


class UnreadCountView(APIView):
    def get(self, request):
        return Response({"unread": services.unread_count(request.user)})


class MarkReadView(APIView):
    def post(self, request, pk):
        services.mark_read(request.user, pk)  # someone else's id simply changes nothing
        return Response({"unread": services.unread_count(request.user)})


class MarkAllReadView(APIView):
    def post(self, request):
        services.mark_all_read(request.user)
        return Response({"unread": 0})
