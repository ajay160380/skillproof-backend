from rest_framework import serializers
from .models import TestAttempt, SkillScore
from skills.serializers import SkillTestSerializer


def _filter_visible_test_cases(test_cases):
    """Strip hidden test cases so expected outputs cannot be leaked via DevTools during live tests."""
    if not isinstance(test_cases, list):
        return test_cases
    visible = []
    for tc in test_cases:
        if isinstance(tc, dict) and tc.get('hidden') is True:
            continue
        visible.append(tc)
    return visible


class SkillScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = SkillScore
        fields = '__all__'


class TestAttemptSerializer(serializers.ModelSerializer):
    test = SkillTestSerializer(read_only=True)
    score = SkillScoreSerializer(read_only=True)

    class Meta:
        model = TestAttempt
        fields = '__all__'
        read_only_fields = ('user', 'status', 'started_at', 'completed_at')

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Never expose hidden test cases to clients
        assigned = data.get('assigned_question')
        if isinstance(assigned, dict) and 'test_cases' in assigned:
            data['assigned_question'] = {
                **assigned,
                'test_cases': _filter_visible_test_cases(assigned.get('test_cases')),
            }
        test_data = data.get('test')
        if isinstance(test_data, dict) and 'test_cases' in test_data:
            data['test'] = {
                **test_data,
                'test_cases': _filter_visible_test_cases(test_data.get('test_cases')),
            }
        return data


class StartAttemptSerializer(serializers.Serializer):
    test_id = serializers.IntegerField()


class SubmitAttemptSerializer(serializers.Serializer):
    code_submission = serializers.CharField(required=False, allow_blank=True, max_length=50000)
    project_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    keystroke_log = serializers.JSONField(required=False)
    cheating_flags = serializers.JSONField(required=False)
