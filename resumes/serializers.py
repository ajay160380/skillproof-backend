import os
from rest_framework import serializers
from .models import Resume
from .utils import get_resume_download_url

ALLOWED_RESUME_EXTENSIONS = {'.pdf', '.docx'}
MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


class ResumeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resume
        fields = ['id', 'user', 'file', 'extracted_skills', 'uploaded_at', 'parsing_status']
        read_only_fields = ['id', 'user', 'extracted_skills', 'uploaded_at', 'parsing_status']

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        if ret.get('file'):
            ret['file'] = get_resume_download_url(ret['file'])
        return ret


class ResumeUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resume
        fields = ['file']

    def validate_file(self, value):
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in ALLOWED_RESUME_EXTENSIONS:
            raise serializers.ValidationError("Only PDF and DOCX files are allowed.")
        if value.size > MAX_RESUME_SIZE_BYTES:
            raise serializers.ValidationError("Resume file size must not exceed 5 MB.")
        return value

