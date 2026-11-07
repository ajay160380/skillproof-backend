from rest_framework import generics
from rest_framework.permissions import IsAuthenticated, AllowAny
from .models import Badge, UserStats
from .serializers import BadgeSerializer, PublicBadgeSerializer, UserStatsSerializer
from django.contrib.auth import get_user_model
from rest_framework.views import APIView
from rest_framework.response import Response

User = get_user_model()

class LeaderboardListView(generics.ListAPIView):
    serializer_class = UserStatsSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return UserStats.objects.all().order_by('-total_points')[:50]

class MyStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        stats, created = UserStats.objects.get_or_create(user=request.user)
        serializer = UserStatsSerializer(stats)
        return Response(serializer.data)

class MyBadgesListView(generics.ListAPIView):
    serializer_class = BadgeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Badge.objects.filter(user=self.request.user).order_by('-issued_at')

class PublicUserBadgesListView(generics.ListAPIView):
    serializer_class = PublicBadgeSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user_id = self.kwargs['user_id']
        return Badge.objects.filter(user_id=user_id).order_by('-issued_at')

from django.shortcuts import get_object_or_404
from django.utils import timezone

class VerifyBadgeView(APIView):
    permission_classes = [AllowAny]
    
    def get(self, request, verification_id):
        badge = get_object_or_404(
            Badge.objects.select_related('skill_category', 'score'),
            verification_id=verification_id
        )
        is_signature_valid = badge.is_signature_valid()
        is_expired = bool(badge.expires_at and badge.expires_at < timezone.now())
        is_revoked = badge.revoked

        # Fully valid credential only if signature matches, not expired, and not revoked
        is_valid = bool(is_signature_valid and not is_expired and not is_revoked)

        return Response({
            'valid': is_valid,
            'is_signature_valid': is_signature_valid,
            'verification_id': str(badge.verification_id),
            'badge_level': badge.badge_level,
            'skill_category': {
                'id': badge.skill_category.id,
                'name': badge.skill_category.name,
                'slug': badge.skill_category.slug if hasattr(badge.skill_category, 'slug') else ''
            },
            'overall_score': badge.score.overall_score if badge.score else 0,
            'sub_scores': badge.score.sub_scores if badge.score else {},
            'issued_at': badge.issued_at,
            'expires_at': badge.expires_at,
            'revoked': badge.revoked,
            'signature': badge.signature
        })
