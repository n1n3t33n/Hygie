from django.urls import path

from apps.notifications.views.notifications import (
    AppareilEnregistrerView, AppareilRetirerView, NotificationLireView, NotificationListView,
    NotificationNonLuesView, NotificationToutLireView,
)

app_name = 'notifications'

urlpatterns = [
    path('', NotificationListView.as_view(), name='notification-list'),
    path('<int:pk>/lire/', NotificationLireView.as_view(), name='notification-lire'),
    path('tout-lire/', NotificationToutLireView.as_view(), name='notification-tout-lire'),
    path('non-lues/', NotificationNonLuesView.as_view(), name='notification-non-lues'),
    path('appareils/', AppareilEnregistrerView.as_view(), name='appareil-enregistrer'),
    path('appareils/<str:jeton>/', AppareilRetirerView.as_view(), name='appareil-retirer'),
]
