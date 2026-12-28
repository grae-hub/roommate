from django.urls import path

from . import views

urlpatterns = [
    path('whoami', views.WhoAmIView.as_view(), name='whoami'),
    path('users', views.UsersView.as_view(), name='users'),
    path('usernames', views.UsernamesView.as_view(), name='usernames'),
    path('users/<str:user_email>', views.UserView.as_view(), name='user'),
    path('users/<str:user_email>/houses', views.UserHousesView.as_view(), name='user_houses'),
    path('users/<str:user_email>/administered-houses', views.UserAdministeredHousesView.as_view(), name='user_administered_houses'),
    path('users/<str:user_email>/pending-houses', views.UserPendingHousesView.as_view(), name='user_pending_houses'),
    path('houses', views.HousesView.as_view(), name='houses'),
    path('houses/<int:house_id>', views.HouseView.as_view(), name='house'),
    path('houses/<int:house_id>/users', views.HouseUsersView.as_view(), name='house_users'),
    path('houses/<int:house_id>/users/<str:user_email>', views.HouseUserView.as_view(), name='house_user'),
    path('houses/<int:house_id>/admins', views.HouseAdminsView.as_view(), name='house_admins'),
    path('houses/<int:house_id>/admins/<str:user_email>', views.HouseAdminView.as_view(), name='house_admin'),
    path('houses/<int:house_id>/pending', views.HousePendingView.as_view(), name='house_pending'),
    path('houses/<int:house_id>/pending/<str:user_email>', views.HousePendingUserView.as_view(), name='house_pending_user'),
    path('houses/<int:house_id>/pending/<str:user_email>/accept', views.HousePendingAcceptView.as_view(), name='house_pending_accept'),
]
