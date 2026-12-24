from rest_framework import viewsets, permissions
from .models import PortfolioProject, Experience, Education, Certification
from .serializers import (
    PortfolioProjectSerializer,
    ExperienceSerializer,
    EducationSerializer,
    CertificationSerializer,
)


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Allow anyone to view public profile sections; only the owner may modify.
    """
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.user == request.user


class BaseUserSectionViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]
    model_cls = None

    def get_queryset(self):
        queryset = self.model_cls.objects.all()
        user_id = self.request.query_params.get('user_id')
        if user_id is not None:
            if not str(user_id).isdigit():
                return queryset.none()
            queryset = queryset.filter(user_id=int(user_id))
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PortfolioProjectViewSet(BaseUserSectionViewSet):
    serializer_class = PortfolioProjectSerializer
    model_cls = PortfolioProject


class ExperienceViewSet(BaseUserSectionViewSet):
    serializer_class = ExperienceSerializer
    model_cls = Experience


class EducationViewSet(BaseUserSectionViewSet):
    serializer_class = EducationSerializer
    model_cls = Education


class CertificationViewSet(BaseUserSectionViewSet):
    serializer_class = CertificationSerializer
    model_cls = Certification
