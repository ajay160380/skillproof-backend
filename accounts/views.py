from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.conf import settings
from .serializers import RegisterSerializer, UserSerializer, PublicUserSerializer
from .oauth import (
    OAuthError,
    exchange_google_code,
    exchange_github_code,
    get_or_create_oauth_user,
    create_onboarding_token,
    verify_onboarding_token,
    generate_unique_username,
)
from django.contrib.auth import get_user_model

User = get_user_model()

class LoginView(TokenObtainPairView):
    permission_classes = (AllowAny,)
    throttle_scope = 'login'

    def post(self, request, *args, **kwargs):
        email = (request.data.get('email') or '').strip().lower()
        if email:
            banned_user = User.objects.filter(email__iexact=email, is_banned=True).first()
            if banned_user:
                reason = banned_user.ban_reason or 'Violation of SkillProof integrity policy.'
                return Response(
                    {'error': f'Account permanently suspended: {reason}'},
                    status=status.HTTP_403_FORBIDDEN,
                )
        return super().post(request, *args, **kwargs)


class NotificationsSummaryView(APIView):
    """Returns real-time notification counts and recent events for the authenticated user."""
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        user = request.user
        unread_messages = 0
        pending_invites = 0
        recent_badges = []

        try:
            from messaging.models import Message
            unread_messages = Message.objects.filter(
                conversation__participants=user,
                read_at__isnull=True,
            ).exclude(sender=user).count()
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Error counting unread messages: %s", exc)

        try:
            from jobs.models import DirectInvite
            pending_invites = DirectInvite.objects.filter(
                candidate=user, status='pending'
            ).count()
        except Exception:
            pass

        try:
            from badges.models import Badge
            recent_badges = list(
                Badge.objects.filter(user=user)
                .select_related('skill_category')
                .order_by('-issued_at')[:5]
                .values('verification_id', 'badge_level', 'issued_at', 'skill_category__name')
            )
        except Exception:
            pass

        return Response({
            'unread_messages': unread_messages,
            'pending_invites': pending_invites,
            'total_unread': unread_messages + pending_invites,
            'recent_badges': recent_badges,
        }, status=status.HTTP_200_OK)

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
    provider_name = ''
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
        except OAuthError as exc:
            return Response({'error': exc.message}, status=exc.status_code)

        normalized_email = profile['email'].strip().lower()
        existing_user = User.objects.filter(email__iexact=normalized_email).first()
        if existing_user:
            if existing_user.is_banned:
                reason = existing_user.ban_reason or 'Violation of SkillProof integrity policy.'
                return Response({'error': f'Account permanently suspended: {reason}'}, status=status.HTTP_403_FORBIDDEN)
            if not existing_user.is_active:
                return Response({'error': 'This account has been deactivated.'}, status=status.HTTP_403_FORBIDDEN)
            if profile.get('github_url') and not existing_user.github_url:
                existing_user.github_url = profile['github_url']
                existing_user.save(update_fields=['github_url'])
            refresh = RefreshToken.for_user(existing_user)
            return Response({
                'needs_onboarding': False,
                'user': UserSerializer(existing_user, context={'request': request}).data,
                'refresh': str(refresh),
                'access': str(refresh.access_token),
                'created': False,
            }, status=status.HTTP_200_OK)

        # New user — DO NOT auto-create silently! Return signed onboarding token so user chooses role & profile details first.
        suggested_username = generate_unique_username(normalized_email.split('@')[0])
        token_payload = {
            'provider': self.__class__.provider_name,
            'email': normalized_email,
            'full_name': profile['full_name'],
            'github_url': profile.get('github_url'),
        }
        onboarding_token = create_onboarding_token(token_payload)
        return Response({
            'needs_onboarding': True,
            'onboarding_token': onboarding_token,
            'profile': {
                **token_payload,
                'suggested_username': suggested_username,
            },
        }, status=status.HTTP_200_OK)


class GoogleOAuthView(BaseOAuthCallbackView):
    provider_name = 'google'
    provider_exchange = staticmethod(exchange_google_code)


class GitHubOAuthView(BaseOAuthCallbackView):
    provider_name = 'github'
    provider_exchange = staticmethod(exchange_github_code)


class CompleteOAuthOnboardingView(APIView):
    """
    Completes account creation after a new user signs in with Google or GitHub
    and selects their role (candidate/recruiter) and profile details.
    """
    permission_classes = [AllowAny]
    throttle_scope = 'register'

    def post(self, request):
        import re

        token = request.data.get('onboarding_token')
        if not token or not isinstance(token, str):
            return Response({'error': 'Onboarding token is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            token_data = verify_onboarding_token(token)
        except OAuthError as exc:
            return Response({'error': exc.message}, status=exc.status_code)

        email = (token_data.get('email') or '').strip().lower()
        if not email:
            return Response({'error': 'Invalid onboarding payload.'}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(email__iexact=email).exists():
            return Response({'error': 'Account already exists. Please sign in.'}, status=status.HTTP_400_BAD_REQUEST)

        # Strictly restrict role to candidate or recruiter
        role = (request.data.get('role') or 'candidate').strip().lower()
        if role not in ('candidate', 'recruiter'):
            return Response({'error': 'Role must be either candidate or recruiter.'}, status=status.HTTP_400_BAD_REQUEST)

        username = (request.data.get('username') or '').strip()
        if len(username) < 3 or not re.match(r'^[\w]+$', username):
            return Response({'error': 'Username must be at least 3 characters (letters, numbers, underscores only).'}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(username__iexact=username).exists():
            return Response({'error': 'Username is already taken.'}, status=status.HTTP_400_BAD_REQUEST)

        full_name = (request.data.get('full_name') or token_data.get('full_name') or username).strip()[:255]
        headline = (request.data.get('headline') or '').strip()[:255]
        company_name = (request.data.get('company_name') or '').strip()[:255]
        github_url = (request.data.get('github_url') or token_data.get('github_url') or '').strip()
        if github_url and not (github_url.startswith('http://') or github_url.startswith('https://')):
            github_url = f'https://{github_url}'

        user = User(
            email=email,
            username=username,
            full_name=full_name,
            role=role,
            headline=headline or None,
            company_name=company_name or None,
            github_url=github_url or None,
        )
        user.set_unusable_password()
        user.save()

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user, context={'request': request}).data,
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'created': True,
        }, status=status.HTTP_201_CREATED)


class ContactInquiryView(APIView):
    """
    Accepts contact form submissions directly inside the app (no mailto: popup).
    Stores every inquiry in the database and automatically sends an email when SMTP is configured.
    """
    permission_classes = [AllowAny]
    throttle_scope = 'register'

    def post(self, request):
        import logging
        from django.core.validators import validate_email
        from django.core.exceptions import ValidationError
        from django.core.mail import send_mail
        from .models import ContactInquiry

        logger = logging.getLogger(__name__)
        name = (request.data.get('name') or '').strip()[:150]
        email = (request.data.get('email') or '').strip().lower()
        subject = (request.data.get('subject') or 'SkillProof Contact').strip()[:200]
        message = (request.data.get('message') or '').strip()[:3000]

        if not name or not email or not message:
            return Response(
                {'error': 'Please fill in your name, email, and message.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_email(email)
        except ValidationError:
            return Response({'error': 'Please enter a valid email address.'}, status=status.HTTP_400_BAD_REQUEST)

        inquiry = ContactInquiry.objects.create(
            name=name,
            email=email,
            subject=subject or 'SkillProof Contact',
            message=message,
        )

        email_sent = False
        receiver = getattr(settings, 'CONTACT_RECEIVER_EMAIL', '') or 'ajaykumar160380@gmail.com'
        if getattr(settings, 'EMAIL_HOST', ''):
            try:
                send_mail(
                    subject=f"[SkillProof Contact] {inquiry.subject}",
                    message=f"From: {inquiry.name} <{inquiry.email}>\n\n{inquiry.message}",
                    from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', receiver),
                    recipient_list=[receiver],
                    fail_silently=False,
                )
                email_sent = True
                inquiry.email_sent = True
                inquiry.save(update_fields=['email_sent'])
            except Exception as exc:
                logger.warning("Contact inquiry %s saved, email delivery failed: %s", inquiry.id, exc)

        return Response({
            'status': 'ok',
            'id': inquiry.id,
            'email_sent': email_sent,
            'message': 'Thank you! Your message has been received. We will reply shortly.',
        }, status=status.HTTP_201_CREATED)


class DeleteAccountView(APIView):
    """Permanently delete the authenticated user's account and associated data."""
    permission_classes = [IsAuthenticated]

    def _perform_delete(self, request):
        import logging
        from django.db import transaction

        logger = logging.getLogger(__name__)
        user = request.user
        data = request.data or {}

        confirmation = str(data.get('confirmation', '')).strip().upper()
        if confirmation != 'DELETE':
            return Response(
                {'error': 'Please type DELETE to confirm permanent account deletion.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.has_usable_password():
            password = data.get('password') or ''
            if not password or not user.check_password(password):
                return Response(
                    {'error': 'Incorrect password. Please enter your current password to delete your account.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            confirm_email = str(data.get('confirm_email', '')).strip().lower()
            if confirm_email != user.email.lower():
                return Response(
                    {'error': 'Please enter your exact account email address to confirm deletion.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        user_id = user.id
        with transaction.atomic():
            user.delete()

        logger.info("User account deleted permanently (id=%s)", user_id)
        return Response(
            {'status': 'deleted', 'message': 'Your account has been permanently deleted.'},
            status=status.HTTP_200_OK,
        )

    def delete(self, request):
        return self._perform_delete(request)

    def post(self, request):
        return self._perform_delete(request)
