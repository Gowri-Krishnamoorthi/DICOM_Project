from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('upload/', views.upload_dicom, name='upload_dicom'),
    path('api/studies/', views.list_studies, name='list_studies'),
    path('api/series/<int:series_id>/', views.get_series, name='get_series'),
    path('api/series/<int:series_id>/volume/', views.get_volume, name='get_volume'),
]