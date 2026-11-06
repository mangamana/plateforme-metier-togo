"""
API des profils : /api/v1/profiles/…, /api/v1/languages/, /api/v1/trainer-profiles/me/

Sécurité :
- toutes les routes `me` exigent le rôle PROFESSIONAL actif et ne portent QUE sur le
  profil de l'utilisateur connecté : les objets d'un autre profil renvoient 404 ;
- le profil public n'est visible que s'il est publié, le compte actif et le rôle actif.
"""

import mimetypes

from django.db import IntegrityError, transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.exceptions import Conflict
from apps.accounts.permissions import HasRole
from apps.accounts.roles import RoleCode
from apps.administration.services import record
from apps.core import files
from apps.professions.services import find_or_propose_skill

from . import services
from .completion import refresh_completion
from .models import (
    Language,
    ProfessionalExperience,
    ProfessionalProfile,
    ProfessionalQualification,
    ProfessionalSkill,
    ProfileLanguage,
    ProfileReport,
    ServiceArea,
    TrainerProfile,
)
from .serializers import (
    AvailabilitySerializer,
    ExperienceSerializer,
    LanguageSerializer,
    ProfessionalProfileSerializer,
    ProfessionalProfileUpdateSerializer,
    ProfessionalSkillSerializer,
    ProfileLanguageSerializer,
    PublicProfileSerializer,
    QualificationSerializer,
    ServiceAreaSerializer,
    TrainerProfileSerializer,
)

IsProfessional = HasRole.for_roles(RoleCode.PROFESSIONAL)
IsTrainer = HasRole.for_roles(RoleCode.TRAINER)


class OwnProfileMixin:
    """Accès au profil professionnel de l'utilisateur connecté."""

    permission_classes = [IsAuthenticated, IsProfessional]

    def get_profile(self) -> ProfessionalProfile:
        if not hasattr(self, "_profile"):
            self._profile = services.get_own_profile(self.request.user)
        return self._profile

    def owner_response(self, profile, status_code=status.HTTP_200_OK):
        profile.refresh_from_db()
        return Response(
            ProfessionalProfileSerializer(profile, context={"request": self.request}).data, status=status_code
        )


# --------------------------------------------------------------------------
# Profil
# --------------------------------------------------------------------------
class ProfileCreateView(OwnProfileMixin, APIView):
    @extend_schema(
        summary="Créer son profil professionnel (rôle PROFESSIONAL requis)",
        request=None,
        responses={201: ProfessionalProfileSerializer},
    )
    def post(self, request):
        profile = services.create_professional_profile(request.user)
        return self.owner_response(profile, status.HTTP_201_CREATED)


class MyProfileView(OwnProfileMixin, APIView):
    @extend_schema(summary="Mon profil professionnel", responses={200: ProfessionalProfileSerializer})
    def get(self, request):
        return self.owner_response(self.get_profile())

    @extend_schema(
        summary="Modifier mon profil (enregistrement progressif)",
        request=ProfessionalProfileUpdateSerializer,
        responses={200: ProfessionalProfileSerializer},
    )
    def patch(self, request):
        profile = self.get_profile()
        serializer = ProfessionalProfileUpdateSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        refresh_completion(profile)
        return self.owner_response(profile)


class PublishView(OwnProfileMixin, APIView):
    @extend_schema(summary="Publier mon profil", request=None, responses={200: ProfessionalProfileSerializer})
    def post(self, request):
        return self.owner_response(services.publish(self.get_profile(), request.user))


class UnpublishView(OwnProfileMixin, APIView):
    @extend_schema(
        summary="Retirer mon profil de la publication (brouillon)",
        request=None,
        responses={200: ProfessionalProfileSerializer},
    )
    def post(self, request):
        return self.owner_response(services.unpublish(self.get_profile()))


class PreviewView(OwnProfileMixin, APIView):
    @extend_schema(
        summary="Prévisualiser mon profil tel que le public le verra", responses={200: PublicProfileSerializer}
    )
    def get(self, request):
        return Response(PublicProfileSerializer(self.get_profile(), context={"request": request}).data)


class PhotoUploadView(OwnProfileMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    @extend_schema(
        summary="Téléverser la photo de profil ou de couverture (JPG, PNG, WebP)",
        request=inline_serializer(
            "PhotoUpload",
            {"kind": serializers.ChoiceField(choices=["profile", "cover"]), "file": serializers.FileField()},
        ),
        responses={200: ProfessionalProfileSerializer},
    )
    def post(self, request):
        profile = self.get_profile()
        services.set_photo(profile, request.data.get("kind", "profile"), request.FILES.get("file"))
        return self.owner_response(profile)


class PhotoDeleteView(OwnProfileMixin, APIView):
    @extend_schema(
        summary="Supprimer la photo de profil ou de couverture", responses={200: ProfessionalProfileSerializer}
    )
    def delete(self, request, kind):
        profile = self.get_profile()
        services.remove_photo(profile, kind)
        return self.owner_response(profile)


class AvailabilityView(OwnProfileMixin, APIView):
    @extend_schema(
        summary="Modifier ma disponibilité",
        request=AvailabilitySerializer,
        responses={200: ProfessionalProfileSerializer},
    )
    def patch(self, request):
        profile = self.get_profile()
        serializer = AvailabilitySerializer(profile, data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        services.update_availability(profile, serializer.validated_data)
        return self.owner_response(profile)


# --------------------------------------------------------------------------
# Éléments du profil (compétences, expériences, qualifications, langues, zones)
# --------------------------------------------------------------------------
class OwnedListCreateView(OwnProfileMixin, generics.ListCreateAPIView):
    """Liste et création d'éléments du profil connecté. Toute écriture recalcule la complétion."""

    model = None
    limit = 30
    limit_label = "éléments"
    duplicate_message = "Cet élément figure déjà sur votre profil."
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.model.objects.none()
        return self.model.objects.filter(profile=self.get_profile())

    def perform_create(self, serializer):
        profile = self.get_profile()
        services.check_limit(self.model.objects.filter(profile=profile), self.limit, self.limit_label)
        try:
            with transaction.atomic():
                serializer.save(profile=profile)
        except IntegrityError as exc:
            raise Conflict(self.duplicate_message, code="duplicate") from exc
        refresh_completion(profile)


class OwnedDetailView(OwnProfileMixin, generics.RetrieveUpdateDestroyAPIView):
    model = None
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.model.objects.none()
        # Un élément d'un autre profil n'existe pas pour l'utilisateur : 404.
        return self.model.objects.filter(profile=self.get_profile())

    def perform_update(self, serializer):
        serializer.save()
        refresh_completion(self.get_profile())

    def perform_destroy(self, instance):
        instance.delete()
        refresh_completion(self.get_profile())


class SkillListCreateView(OwnedListCreateView):
    model = ProfessionalSkill
    serializer_class = ProfessionalSkillSerializer
    limit, limit_label = services.MAX_SKILLS, "compétences"
    duplicate_message = "Cette compétence figure déjà sur votre profil."

    def get_queryset(self):
        return super().get_queryset().select_related("skill")

    def perform_create(self, serializer):
        name = serializer.validated_data.pop("skill_name", None)
        if not serializer.validated_data.get("skill"):
            serializer.validated_data["skill"] = find_or_propose_skill(name, self.request.user)
        super().perform_create(serializer)


class SkillDetailView(OwnedDetailView):
    model = ProfessionalSkill
    serializer_class = ProfessionalSkillSerializer

    def perform_update(self, serializer):
        # La compétence elle-même ne change pas : on supprime et on en ajoute une autre.
        serializer.validated_data.pop("skill", None)
        serializer.validated_data.pop("skill_name", None)
        super().perform_update(serializer)


class ExperienceListCreateView(OwnedListCreateView):
    model = ProfessionalExperience
    serializer_class = ExperienceSerializer
    limit, limit_label = services.MAX_EXPERIENCES, "expériences"


class ExperienceDetailView(OwnedDetailView):
    model = ProfessionalExperience
    serializer_class = ExperienceSerializer


class QualificationListCreateView(OwnedListCreateView):
    model = ProfessionalQualification
    serializer_class = QualificationSerializer
    limit, limit_label = services.MAX_QUALIFICATIONS, "qualifications"


class QualificationDetailView(OwnedDetailView):
    model = ProfessionalQualification
    serializer_class = QualificationSerializer

    def perform_destroy(self, instance):
        files.delete_file(instance.document)
        super().perform_destroy(instance)


class LanguageListCreateView(OwnedListCreateView):
    model = ProfileLanguage
    serializer_class = ProfileLanguageSerializer
    limit, limit_label = 15, "langues"
    duplicate_message = "Cette langue figure déjà sur votre profil."


class LanguageDetailView(OwnedDetailView):
    model = ProfileLanguage
    serializer_class = ProfileLanguageSerializer


class ServiceAreaListCreateView(OwnedListCreateView):
    model = ServiceArea
    serializer_class = ServiceAreaSerializer
    limit, limit_label = services.MAX_SERVICE_AREAS, "zones d'intervention"
    duplicate_message = "Cette localité figure déjà dans vos zones d'intervention."


class ServiceAreaDetailView(OwnedDetailView):
    model = ServiceArea
    serializer_class = ServiceAreaSerializer


# --------------------------------------------------------------------------
# Justificatifs privés des qualifications
# --------------------------------------------------------------------------
class QualificationDocumentView(OwnProfileMixin, APIView):
    """Téléverser / supprimer le justificatif (privé) d'une de MES qualifications."""

    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    def get_qualification(self, pk) -> ProfessionalQualification:
        return get_object_or_404(ProfessionalQualification, pk=pk, profile=self.get_profile())

    @extend_schema(
        summary="Joindre un justificatif privé (PDF, JPG, PNG) — ne vaut pas vérification",
        request=inline_serializer("DocumentUpload", {"file": serializers.FileField()}),
        responses={200: QualificationSerializer},
    )
    def post(self, request, pk):
        qualification = self.get_qualification(pk)
        checked = files.check_upload(request.FILES.get("file"), files.DOCUMENT)
        old = qualification.document.name if qualification.document else None
        if checked.real_format == "pdf":
            checked.file.seek(0)
            qualification.document.save(files.random_name("pdf"), checked.file, save=False)
        else:
            processed = files.process_image(checked)
            qualification.document.save(files.random_name("webp"), processed.content, save=False)
        qualification.document_name = checked.original_name
        qualification.save(update_fields=["document", "document_name"])
        if old:
            qualification.document.storage.delete(old)
        return Response(QualificationSerializer(qualification).data)

    @extend_schema(summary="Supprimer le justificatif", responses={200: QualificationSerializer})
    def delete(self, request, pk):
        qualification = self.get_qualification(pk)
        files.delete_file(qualification.document)
        qualification.document = ""
        qualification.document_name = ""
        qualification.save(update_fields=["document", "document_name"])
        return Response(QualificationSerializer(qualification).data)


class QualificationDocumentDownloadView(APIView):
    """
    Téléchargement d'un justificatif : réservé au titulaire et aux administrateurs.
    Chaque consultation par un administrateur est inscrite au journal d'audit.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Télécharger un justificatif privé (titulaire ou administrateur)",
        responses={(200, "application/octet-stream"): bytes},
    )
    def get(self, request, pk):
        qualification = ProfessionalQualification.objects.select_related("profile").filter(pk=pk).first()
        is_owner = qualification is not None and qualification.profile.user_id == request.user.pk
        if qualification is None or not (is_owner or request.user.is_platform_admin) or not qualification.document:
            raise NotFound("Document introuvable.")
        if not is_owner:
            record("qualification.document_viewed", target=qualification, actor=request.user)
        content_type = mimetypes.guess_type(qualification.document.name)[0] or "application/octet-stream"
        response = FileResponse(
            qualification.document.open("rb"),
            as_attachment=True,
            filename=qualification.document_name or qualification.document.name.rsplit("/", 1)[-1],
            content_type=content_type,
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


# --------------------------------------------------------------------------
# Public
# --------------------------------------------------------------------------
class PublicProfileView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Profil public (publié, compte et rôle actifs)", responses={200: PublicProfileSerializer})
    def get(self, request, slug):
        profile = (
            ProfessionalProfile.objects.select_related(
                "user", "main_profession__category", "region", "prefecture", "commune", "quarter"
            )
            .filter(slug=slug)
            .first()
        )
        if profile is None or not services.is_publicly_visible(profile):
            raise NotFound("Ce profil n'existe pas ou n'est pas publié.")
        return Response(PublicProfileSerializer(profile, context={"request": request}).data)


class ProfileReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfileReport
        fields = ["reason", "details"]


class ProfileReportView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "profile_report"

    @extend_schema(summary="Signaler un profil", request=ProfileReportSerializer, responses={201: None})
    def post(self, request, slug):
        profile = ProfessionalProfile.objects.filter(slug=slug).first()
        if profile is None or not services.is_publicly_visible(profile):
            raise NotFound("Ce profil n'existe pas ou n'est pas publié.")
        if profile.user_id == request.user.pk:
            raise Conflict("Vous ne pouvez pas signaler votre propre profil.", code="own_profile")
        serializer = ProfileReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save(profile=profile, reporter=request.user)
        except IntegrityError as exc:
            raise Conflict("Vous avez déjà signalé ce profil.", code="already_reported") from exc
        return Response(
            {"detail": "Merci, votre signalement sera examiné par l'administration."}, status=status.HTTP_201_CREATED
        )


class LanguageListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = None
    serializer_class = LanguageSerializer
    queryset = Language.objects.filter(is_active=True)


# --------------------------------------------------------------------------
# Profil formateur
# --------------------------------------------------------------------------
class TrainerProfileView(APIView):
    permission_classes = [IsAuthenticated, IsTrainer]

    def _get(self, request) -> TrainerProfile:
        profile = TrainerProfile.objects.filter(user=request.user).first()
        if profile is None:
            raise NotFound("Vous n'avez pas encore de profil formateur.", code="profile_not_found")
        return profile

    @extend_schema(summary="Mon profil formateur", responses={200: TrainerProfileSerializer})
    def get(self, request):
        return Response(TrainerProfileSerializer(self._get(request)).data)

    @extend_schema(
        summary="Créer mon profil formateur (rôle TRAINER requis)",
        request=TrainerProfileSerializer,
        responses={201: TrainerProfileSerializer},
    )
    def post(self, request):
        serializer = TrainerProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = services.create_trainer_profile(request.user)
        serializer = TrainerProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Modifier mon profil formateur",
        request=TrainerProfileSerializer,
        responses={200: TrainerProfileSerializer},
    )
    def patch(self, request):
        serializer = TrainerProfileSerializer(self._get(request), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
