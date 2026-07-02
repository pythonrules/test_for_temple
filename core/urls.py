from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('membership/', views.membership_view, name='membership'),
    path('donate/', views.donate_view, name='donate'),
    path('events/', views.events_view, name='events'),
    path('rentals/', views.rental_view, name='rentals'),
]
