from rest_framework import serializers
from .models import PortfolioProject, Experience, Education, Certification


class PortfolioProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioProject
        fields = [
            'id', 'user', 'title', 'description', 'project_url',
            'repository_url', 'image_url', 'technologies_used',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['user', 'created_at', 'updated_at']


class ExperienceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Experience
        fields = [
            'id', 'user', 'title', 'company', 'location', 'employment_type',
            'start_date', 'end_date', 'description', 'skills', 'created_at'
        ]
        read_only_fields = ['user', 'created_at']


class EducationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Education
        fields = [
            'id', 'user', 'school', 'degree', 'field_of_study',
            'start_date', 'end_date', 'grade', 'description', 'skills', 'created_at'
        ]
        read_only_fields = ['user', 'created_at']


class CertificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Certification
        fields = [
            'id', 'user', 'name', 'issuing_organization', 'issue_date',
            'credential_id', 'credential_url', 'created_at'
        ]
        read_only_fields = ['user', 'created_at']
