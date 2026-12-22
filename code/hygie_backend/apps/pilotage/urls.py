from django.urls import path

from apps.pilotage.views.statistiques import StatistiquesView

app_name = 'pilotage'

urlpatterns = [
    path('statistiques/', StatistiquesView.as_view(), name='statistiques'),
]
