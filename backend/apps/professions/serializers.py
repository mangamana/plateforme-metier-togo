from rest_framework import serializers

from .models import Profession, ProfessionCategory, ProfessionSpecialty, ProfessionSuggestion, Skill


class ProfessionCategorySerializer(serializers.ModelSerializer):
    profession_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ProfessionCategory
        fields = ["id", "name", "slug", "description", "icon", "profession_count"]


class ProfessionSpecialtySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfessionSpecialty
        fields = ["id", "name", "slug"]


class ProfessionSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()

    class Meta:
        model = Profession
        fields = ["id", "name", "slug", "description", "synonyms", "category"]

    def get_category(self, obj) -> dict:
        return {"id": obj.category_id, "name": obj.category.name, "slug": obj.category.slug}


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name", "status"]


class ProfessionDetailSerializer(ProfessionSerializer):
    specialties = serializers.SerializerMethodField()
    skills = serializers.SerializerMethodField()

    class Meta(ProfessionSerializer.Meta):
        fields = [*ProfessionSerializer.Meta.fields, "specialties", "skills"]

    def get_specialties(self, obj) -> list[dict]:
        return ProfessionSpecialtySerializer(obj.specialties.filter(is_active=True), many=True).data

    def get_skills(self, obj) -> list[dict]:
        skills = obj.skills.filter(is_active=True, status=Skill.Status.VALIDATED)
        return SkillSerializer(skills, many=True).data


class ProfessionSuggestionSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(
        queryset=ProfessionCategory.objects.filter(is_active=True), required=False, allow_null=True
    )

    class Meta:
        model = ProfessionSuggestion
        fields = ["id", "name", "category", "description", "status", "created_at"]
        read_only_fields = ["id", "status", "created_at"]

    def validate_name(self, value):
        value = " ".join(value.split())
        if len(value) < 3:
            raise serializers.ValidationError("Le nom du métier est trop court.")
        if Profession.objects.filter(name__iexact=value, is_active=True).exists():
            raise serializers.ValidationError("Ce métier existe déjà dans la liste.")
        return value
