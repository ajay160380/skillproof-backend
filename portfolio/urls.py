from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    PortfolioProjectViewSet,
    ExperienceViewSet,
    EducationViewSet,
    CertificationViewSet,
)

router = DefaultRouter()
router.register(r'projects', PortfolioProjectViewSet, basename='portfolio-project')
router.register(r'experiences', ExperienceViewSet, basename='portfolio-experience')
router.register(r'educations', EducationViewSet, basename='portfolio-education')
router.register(r'certifications', CertificationViewSet, basename='portfolio-certification')

urlpatterns = [
    path('', include(router.urls)),
]
