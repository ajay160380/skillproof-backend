from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    RegisterView,
    LoginView,
    LogoutView,
    UserProfileView,
    CheckUsernameView,
    PublicProfileView,
    OAuthConfigView,
    GoogleOAuthView,
    GitHubOAuthView,
    CompleteOAuthOnboardingView,
    NotificationsSummaryView,
    ContactInquiryView,
    RequestDeleteAccountOTPView,
    DeleteAccountView,
)

# URLs for user accounts (registration, login, profile management)
urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('refresh/', TokenRefreshView.as_view(), name='refresh'),
    path('notifications/', NotificationsSummaryView.as_view(), name='notifications_summary'),
    path('contact/', ContactInquiryView.as_view(), name='contact_inquiry'),
    path('oauth/config/', OAuthConfigView.as_view(), name='oauth_config'),
    path('oauth/google/', GoogleOAuthView.as_view(), name='oauth_google'),
    path('oauth/github/', GitHubOAuthView.as_view(), name='oauth_github'),
    path('oauth/complete/', CompleteOAuthOnboardingView.as_view(), name='oauth_complete'),
    path('me/', UserProfileView.as_view(), name='user_profile'),
    path('delete-account/send-otp/', RequestDeleteAccountOTPView.as_view(), name='delete_account_send_otp'),
    path('delete-account/', DeleteAccountView.as_view(), name='delete_account'),
    path('check-username/', CheckUsernameView.as_view(), name='check_username'),
    path('profile/<str:username>/', PublicProfileView.as_view(), name='public_profile'),
]
