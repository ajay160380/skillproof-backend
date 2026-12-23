from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.conf import settings
from .serializers import RegisterSerializer, UserSerializer, PublicUserSerializer
from .oauth import OAuthError, exchange_google_code, exchange_github_code, get_or_create_oauth_user
from django.contrib.auth import get_user_model

User = get_user_model()

class LoginView(TokenObtainPairView):
    permission_classes = (AllowAny,)
    throttle_scope = 'login'

class LogoutView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response({'error': 'Refresh token is required.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'message': 'Logged out successfully.'}, status=status.HTTP_200_OK)
        except Exception:
            return Response({'error': 'Invalid or expired token.'}, status=status.HTTP_400_BAD_REQUEST)

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer
    throttle_scope = 'register'

    def create(self, request, *args, **kwargs):
        email = request.data.get('email')
        if email and User.objects.filter(email__iexact=email.strip().lower()).exists():
            return Response({"error": "Account already exists. Please log in."}, status=status.HTTP_400_BAD_REQUEST)
            
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        
        # Generate tokens
        refresh = RefreshToken.for_user(user)
        return Response({
            "user": UserSerializer(user, context=self.get_serializer_context()).data,
            "refresh": str(refresh),
            "access": str(refresh.access_token),
        }, status=status.HTTP_201_CREATED)

class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = (IsAuthenticated,)

    def get_object(self):
        return self.request.user

class CheckUsernameView(generics.GenericAPIView):
    permission_classes = (AllowAny,)
    
    def get(self, request, *args, **kwargs):
        username = request.query_params.get('username')
        if not username:
            return Response({"error": "Username parameter is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        import re
        if not re.match(r'^[\w]+$', username):
            return Response({"available": False, "error": "Letters, numbers, and underscores only"}, status=status.HTTP_200_OK)
            
        exists = User.objects.filter(username__iexact=username).exists()
        return Response({"available": not exists}, status=status.HTTP_200_OK)

class PublicProfileView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, username, *args, **kwargs):
        try:
            # Case-insensitive lookup strictly by username
            user = User.objects.get(username__iexact=username)
        except User.DoesNotExist:
            return Response({'error': 'Profile not found'}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PublicUserSerializer(user)
        return Response(serializer.data, status=status.HTTP_200_OK)


class OAuthConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        google_client_id = getattr(settings, 'GOOGLE_OAUTH_CLIENT_ID', '')
        google_secret = getattr(settings, 'GOOGLE_OAUTH_CLIENT_SECRET', '')
        github_client_id = getattr(settings, 'GITHUB_OAUTH_CLIENT_ID', '')
        github_secret = getattr(settings, 'GITHUB_OAUTH_CLIENT_SECRET', '')
        return Response({
            'google': {
                'enabled': bool(google_client_id and google_secret),
                'client_id': google_client_id if (google_client_id and google_secret) else None,
            },
            'github': {
                'enabled': bool(github_client_id and github_secret),
                'client_id': github_client_id if (github_client_id and github_secret) else None,
            },
        })


class BaseOAuthCallbackView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = 'login'
    provider_exchange = None

    def post(self, request):
        code = request.data.get('code')
        redirect_uri = request.data.get('redirect_uri')
        if not code or not isinstance(code, str):
            return Response({'error': 'Authorization code is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if not redirect_uri or not isinstance(redirect_uri, str):
            return Response({'error': 'redirect_uri is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            profile = self.__class__.provider_exchange(code.strip(), redirect_uri.strip())
            user, created = get_or_create_oauth_user(
                email=profile['email'],
                full_name=profile['full_name'],
                github_url=profile.get('github_url'),
            )
        except OAuthError as exc:
            return Response({'error': exc.message}, status=exc.status_code)

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user, context={'request': request}).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'created': created,
        }, status=status.HTTP_200_OK)


class GoogleOAuthView(BaseOAuthCallbackView):
    provider_exchange = staticmethod(exchange_google_code)


class GitHubOAuthView(BaseOAuthCallbackView):
    provider_exchange = staticmethod(exchange_github_code)
