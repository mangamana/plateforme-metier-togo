"""
API du module Formation. Les droits sont contrôlés par `services` (formation d'un autre → 404, action non
autorisée → 403) ; les vues se limitent à lire les entrées, appeler les services et sérialiser.
"""

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import HasRole
from apps.accounts.roles import RoleCode
from apps.organizations.models import OrganizationMember, OrganizationProfile
from apps.profiles.models import TrainerProfile
from apps.profiles.reputation import reputation

from . import centers, selectors, services
from .models import (
    AcquiredSkill,
    Training,
    TrainingApplication,
    TrainingCertificate,
    TrainingModule,
    TrainingSession,
    trainer_public_name,
)
from .pdf import render_certificate
from .serializers import (
    AcquiredSkillSerializer,
    ApplicationCreateSerializer,
    ApplicationSerializer,
    AttendanceInputSerializer,
    CategorySerializer,
    CenterSerializer,
    CertificateIssueSerializer,
    CertificateSerializer,
    CompleteApplicationSerializer,
    InviteSerializer,
    ManagedTrainingSerializer,
    ManagerApplicationSerializer,
    MarkModuleSerializer,
    MemberSerializer,
    ModuleSerializer,
    RemarksSerializer,
    ReorderSerializer,
    SessionSerializer,
    SkillVisibilitySerializer,
    TrainerPublicSerializer,
    TrainingCancelSerializer,
    TrainingCardSerializer,
    TrainingDecisionSerializer,
    TrainingDetailSerializer,
    TrainingReportSerializer,
    TrainingWriteSerializer,
)

Status = Training.Status
CERTIFICATE_NOTICE = (
    "Attestation de suivi délivrée par Artimets : ce n'est ni un diplôme ni une certification reconnue par l'État."
)
CATALOG_PARAMETERS = [
    OpenApiParameter("q", str, description="Mot-clé (titre, description, métier, compétence, formateur, centre)"),
    OpenApiParameter("category", int),
    OpenApiParameter("profession", int),
    OpenApiParameter("skill", int),
    OpenApiParameter("level", str, enum=Training.Level.values),
    OpenApiParameter("training_type", str, enum=Training.TrainingType.values),
    OpenApiParameter("modality", str, enum=Training.Modality.values),
    OpenApiParameter("region", int, description="Région, préfecture ou commune (inclut les localités enfants)"),
    OpenApiParameter("commune", int),
    OpenApiParameter("free", bool),
    OpenApiParameter("price_min", int),
    OpenApiParameter("price_max", int),
    OpenApiParameter("start_after", str),
    OpenApiParameter("start_before", str),
    OpenApiParameter("organization", str, description="Slug du centre"),
    OpenApiParameter("trainer", str, description="Identifiant du formateur"),
    OpenApiParameter("ordering", str, enum=selectors.SORT_HELP),
]


def get_training(pk, user=None, *, public=False) -> Training:
    """Formation visible : publique, ou gérée par l'utilisateur. Sinon 404 (aucune fuite d'existence)."""
    training = selectors.with_seats(selectors.base_queryset()).filter(pk=pk).first()
    if training is None:
        raise NotFound("Formation introuvable.")
    if user is not None and user.is_authenticated and services.can_manage(user, training):
        return training
    if not selectors.is_visible_to_public(training):
        raise NotFound("Formation introuvable.")
    return training


def managed(pk, user) -> Training:
    training = selectors.with_seats(selectors.base_queryset()).filter(pk=pk).first()
    if training is None:
        raise NotFound("Formation introuvable.")
    services.require_manage(user, training)
    return training


def get_application(pk, user) -> TrainingApplication:
    """Candidature visible de l'apprenant concerné ou du formateur de la formation ; sinon 404."""
    application = (
        TrainingApplication.objects.select_related(
            "training", "learner", "training__organization", "training__trainer", "training__owner"
        )
        .prefetch_related("acquired_skills__skill", "acquired_skills__training")
        .filter(pk=pk)
        .first()
    )
    if application is None or not (
        application.learner_id == user.pk or services.can_manage(user, application.training)
    ):
        raise NotFound("Candidature introuvable.")
    return application


def application_payload(request, application) -> dict:
    serializer_class = (
        ManagerApplicationSerializer
        if services.can_manage(request.user, application.training)
        else ApplicationSerializer
    )
    return serializer_class(application, context={"request": request}).data


def training_payload(request, training: Training) -> dict:
    fresh = selectors.with_seats(selectors.base_queryset()).get(pk=training.pk)
    return ManagedTrainingSerializer(fresh, context={"request": request}).data


class TrainerRole(HasRole.for_roles(RoleCode.TRAINER, RoleCode.TRAINING_CENTER)):
    message = "Activez le rôle Formateur indépendant ou Centre de formation."


# --------------------------------------------------------------------------
# Catalogue et formations
# --------------------------------------------------------------------------
class CategoryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CategorySerializer
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        from django.db.models import Count, Q

        from apps.professions.models import ProfessionCategory

        return (
            ProfessionCategory.objects.filter(is_active=True)
            .annotate(
                open_trainings=Count("trainings", filter=Q(trainings__status__in=("PUBLISHED", "FULL")), distinct=True)
            )
            .order_by("display_order", "name")
        )


class TrainingListCreateView(generics.ListCreateAPIView):
    """GET : catalogue public. POST : créer une formation (formateur ou centre)."""

    serializer_class = TrainingCardSerializer
    filter_backends = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "training_create"

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), TrainerRole()]
        return [AllowAny()]

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(parameters=CATALOG_PARAMETERS)
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Training.objects.none()
        return selectors.public_catalog(self.request.query_params)

    @extend_schema(request=TrainingWriteSerializer, responses={201: ManagedTrainingSerializer})
    def post(self, request, *args, **kwargs):
        serializer = TrainingWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        as_center = data.pop("as_center", False)
        with transaction.atomic():
            training = services.create_training(request.user, data, as_center=as_center)
        return Response(training_payload(request, training), status=status.HTTP_201_CREATED)


class MyTrainingsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, TrainerRole]
    serializer_class = ManagedTrainingSerializer
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Training.objects.none()
        queryset = selectors.managed_trainings(self.request.user)
        if self.request.query_params.get("status") in Training.Status.values:
            queryset = queryset.filter(status=self.request.query_params["status"])
        return queryset.order_by("-created_at")


class MyTrainingStatsView(APIView):
    permission_classes = [IsAuthenticated, TrainerRole]

    @extend_schema(
        responses=inline_serializer(
            "TrainingStats",
            {
                "published_trainings": serializers.IntegerField(),
                "total_trainings": serializers.IntegerField(),
                "applications": serializers.IntegerField(),
                "pending_applications": serializers.IntegerField(),
                "accepted_learners": serializers.IntegerField(),
                "completed_trainings": serializers.IntegerField(),
                "in_progress_trainings": serializers.IntegerField(),
            },
        )
    )
    def get(self, request):
        return Response(selectors.stats(selectors.managed_trainings(request.user)))


class TrainingDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: TrainingDetailSerializer})
    def get(self, request, pk):
        training = get_training(pk, request.user)
        if request.user.is_authenticated and services.can_manage(request.user, training):
            return Response(training_payload(request, training))
        return Response(TrainingDetailSerializer(training, context={"request": request}).data)

    @extend_schema(request=TrainingWriteSerializer, responses={200: ManagedTrainingSerializer})
    def patch(self, request, pk):
        if not request.user.is_authenticated:
            raise PermissionDenied("Connexion requise.")
        training = managed(pk, request.user)
        serializer = TrainingWriteSerializer(training, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("as_center", None)
        services.update_training(training, request.user, data)
        return Response(training_payload(request, training))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        if not request.user.is_authenticated:
            raise PermissionDenied("Connexion requise.")
        services.delete_training(managed(pk, request.user), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TrainingActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=TrainingCancelSerializer, responses={200: ManagedTrainingSerializer})
    def post(self, request, pk):
        training = managed(pk, request.user)
        if self.action_name == "cancel":
            reason = TrainingCancelSerializer(data=request.data)
            reason.is_valid(raise_exception=True)
            services.cancel(training, request.user, reason.validated_data["reason"])
        else:
            getattr(services, self.action_name)(training, request.user)
        return Response(training_payload(request, training))


class TrainingImageView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    @extend_schema(
        request=inline_serializer(
            "TrainingImageUpload", {"file": serializers.ImageField(), "kind": serializers.CharField(required=False)}
        ),
        responses={200: ManagedTrainingSerializer},
    )
    def post(self, request, pk):
        training = managed(pk, request.user)
        upload = request.FILES.get("file")
        if upload is None:
            raise serializers.ValidationError({"file": ["Aucun fichier envoyé."]})
        if request.data.get("kind") == "gallery":
            services.add_gallery_image(training, request.user, upload)
        else:
            services.set_cover(training, request.user, upload)
        return Response(training_payload(request, training))


class TrainingGalleryDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, pk, image_id):
        services.remove_gallery_image(managed(pk, request.user), request.user, image_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TrainingReportView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "abuse_report"

    @extend_schema(request=TrainingReportSerializer, responses={201: None})
    def post(self, request, pk):
        training = get_training(pk, request.user)
        serializer = TrainingReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.report_training(request.user, training, **serializer.validated_data)
        return Response(
            {"detail": "Merci, votre signalement sera examiné par l'administration."}, status=status.HTTP_201_CREATED
        )


# --------------------------------------------------------------------------
# Candidatures
# --------------------------------------------------------------------------
class TrainingApplicationsView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "training_apply"

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=TrainingApplication.Status.values)],
        responses={200: ManagerApplicationSerializer(many=True)},
    )
    def get(self, request, pk):
        training = managed(pk, request.user)
        queryset = training.applications.select_related("learner", "training").prefetch_related(
            "acquired_skills__skill", "acquired_skills__training"
        )
        if request.query_params.get("status") in TrainingApplication.Status.values:
            queryset = queryset.filter(status=request.query_params["status"])
        return Response(ManagerApplicationSerializer(queryset, many=True, context={"request": request}).data)

    @extend_schema(request=ApplicationCreateSerializer, responses={201: ApplicationSerializer})
    def post(self, request, pk):
        training = get_training(pk, request.user)
        serializer = ApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = services.apply(request.user, training, dict(serializer.validated_data))
        return Response(
            ApplicationSerializer(application, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class MyApplicationsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ApplicationSerializer
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TrainingApplication.objects.none()
        queryset = (
            TrainingApplication.objects.filter(learner=self.request.user)
            .select_related("training", "training__organization", "training__trainer")
            .prefetch_related("acquired_skills__skill", "acquired_skills__training")
        )
        if self.request.query_params.get("status") in TrainingApplication.Status.values:
            queryset = queryset.filter(status=self.request.query_params["status"])
        return queryset.order_by("-created_at")


class ApplicationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ManagerApplicationSerializer})
    def get(self, request, pk):
        return Response(application_payload(request, get_application(pk, request.user)))


class ApplicationActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=TrainingDecisionSerializer, responses={200: ManagerApplicationSerializer})
    def post(self, request, pk):
        application = get_application(pk, request.user)
        if self.action_name == "cancel":
            services.cancel_application(application, request.user)
        elif self.action_name == "complete":
            serializer = CompleteApplicationSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            services.complete_application(application, request.user, serializer.validated_data["skills"])
        else:
            serializer = TrainingDecisionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            services.decide(application, request.user, self.action_name, serializer.validated_data["note"])
        return Response(application_payload(request, get_application(pk, request.user)))


class ApplicationRemarksView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=RemarksSerializer, responses={200: ManagerApplicationSerializer})
    def patch(self, request, pk):
        application = get_application(pk, request.user)
        serializer = RemarksSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_remarks(application, request.user, serializer.validated_data["trainer_remarks"])
        return Response(application_payload(request, application))


# --------------------------------------------------------------------------
# Modules, progression, séances, présences
# --------------------------------------------------------------------------
class TrainingModulesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: ModuleSerializer(many=True)})
    def get(self, request, pk):
        training = get_training(pk, request.user)
        if services.can_manage(request.user, training):
            modules = training.modules.all()
            context = {"request": request}
        else:
            application = training.applications.filter(
                learner=request.user, status=TrainingApplication.Status.ACCEPTED
            ).first()
            if application is None:
                raise NotFound("Formation introuvable.")
            modules = training.modules.filter(status=TrainingModule.Status.AVAILABLE)
            context = {"request": request, "application": application}
        return Response(ModuleSerializer(modules, many=True, context=context).data)

    @extend_schema(request=ModuleSerializer, responses={201: ModuleSerializer})
    def post(self, request, pk):
        training = managed(pk, request.user)
        serializer = ModuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        module = services.create_module(training, request.user, dict(serializer.validated_data))
        return Response(ModuleSerializer(module, context={"request": request}).data, status=status.HTTP_201_CREATED)


class TrainingModulesReorderView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ReorderSerializer, responses={200: ModuleSerializer(many=True)})
    def post(self, request, pk):
        training = managed(pk, request.user)
        serializer = ReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        modules = services.reorder_modules(training, request.user, serializer.validated_data["ids"])
        return Response(ModuleSerializer(modules, many=True, context={"request": request}).data)


def get_module(pk, user) -> TrainingModule:
    module = TrainingModule.objects.select_related("training").filter(pk=pk).first()
    if module is None:
        raise NotFound("Module introuvable.")
    services.require_manage(user, module.training)
    return module


class ModuleDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ModuleSerializer, responses={200: ModuleSerializer})
    def patch(self, request, pk):
        module = get_module(pk, request.user)
        serializer = ModuleSerializer(module, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_module(module, request.user, dict(serializer.validated_data))
        return Response(ModuleSerializer(module, context={"request": request}).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        services.delete_module(get_module(pk, request.user), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ModuleCompleteForAllView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=None, responses=inline_serializer("ModuleCompleted", {"updated": serializers.IntegerField()})
    )
    def post(self, request, pk):
        return Response({"updated": services.mark_module_for_all(get_module(pk, request.user), request.user)})


class ProgressView(APIView):
    """GET ?application=<id> : modules et progression réelle. POST : marquer un module terminé (formateur)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("application", str, required=True)],
        responses=inline_serializer(
            "ProgressDetail",
            {
                "progress": serializers.DictField(),
                "modules": ModuleSerializer(many=True),
                "attendance": serializers.DictField(),
            },
        ),
    )
    def get(self, request):
        application = (
            get_application(request.query_params.get("application"), request.user)
            if request.query_params.get("application")
            else None
        )
        if application is None:
            raise serializers.ValidationError({"application": ["Ce paramètre est obligatoire."]})
        modules = application.training.modules.filter(status=TrainingModule.Status.AVAILABLE)
        return Response(
            {
                "progress": services.progress_of(application),
                "modules": ModuleSerializer(
                    modules, many=True, context={"request": request, "application": application}
                ).data,
                "attendance": services.attendance_summary(application),
            }
        )

    @extend_schema(
        request=MarkModuleSerializer,
        responses={200: inline_serializer("ProgressUpdated", {"progress": serializers.DictField()})},
    )
    def post(self, request):
        serializer = MarkModuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        application = get_application(data["application"], request.user)
        module = get_object_or_404(TrainingModule, pk=data["module"])
        progress = services.mark_module(application, module, request.user, data["completed"], data["note"])
        return Response({"progress": progress})


class TrainingSessionsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: SessionSerializer(many=True)})
    def get(self, request, pk):
        training = get_training(pk, request.user)
        if (
            not services.can_manage(request.user, training)
            and not training.applications.filter(learner=request.user, status="ACCEPTED").exists()
        ):
            raise NotFound("Formation introuvable.")
        return Response(SessionSerializer(training.sessions.all(), many=True).data)

    @extend_schema(request=SessionSerializer, responses={201: SessionSerializer})
    def post(self, request, pk):
        training = managed(pk, request.user)
        serializer = SessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = services.create_session(training, request.user, dict(serializer.validated_data))
        return Response(SessionSerializer(session).data, status=status.HTTP_201_CREATED)


class AttendanceView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("session", str, required=True)],
        responses={200: inline_serializer("AttendanceList", {"results": serializers.ListField()})},
    )
    def get(self, request):
        session = get_object_or_404(
            TrainingSession.objects.select_related("training"), pk=request.query_params.get("session")
        )
        services.require_manage(request.user, session.training)
        rows = session.attendance.select_related("application__learner")
        return Response(
            {
                "results": [
                    {
                        "application": str(r.application_id),
                        "learner": f"{r.application.learner.first_name} {r.application.learner.last_name}".strip(),
                        "status": r.status,
                        "note": r.note,
                    }
                    for r in rows
                ]
            }
        )

    @extend_schema(
        request=AttendanceInputSerializer,
        responses={200: inline_serializer("AttendanceSaved", {"saved": serializers.IntegerField()})},
    )
    def post(self, request):
        serializer = AttendanceInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = get_object_or_404(
            TrainingSession.objects.select_related("training"), pk=serializer.validated_data["session"]
        )
        saved = services.record_attendance(session, request.user, serializer.validated_data["records"])
        return Response({"saved": len(saved)})


# --------------------------------------------------------------------------
# Compétences acquises et attestations
# --------------------------------------------------------------------------
class AcquiredSkillsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AcquiredSkillSerializer
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AcquiredSkill.objects.none()
        return AcquiredSkill.objects.filter(learner=self.request.user).select_related(
            "skill", "training", "training__organization", "training__trainer"
        )


class AcquiredSkillDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=SkillVisibilitySerializer, responses={200: AcquiredSkillSerializer})
    def patch(self, request, pk):
        serializer = SkillVisibilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        acquired = services.set_skill_visibility(request.user, pk, serializer.validated_data["is_public"])
        return Response(AcquiredSkillSerializer(acquired).data)


class CertificatesView(APIView):
    """GET : mes attestations (apprenant). POST : délivrer l'attestation d'un apprenant (formateur)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: CertificateSerializer(many=True)})
    def get(self, request):
        queryset = TrainingCertificate.objects.filter(application__learner=request.user)
        return Response(CertificateSerializer(queryset, many=True).data)

    @extend_schema(request=CertificateIssueSerializer, responses={201: CertificateSerializer})
    def post(self, request):
        serializer = CertificateIssueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = get_application(serializer.validated_data["application"], request.user)
        certificate = services.issue_certificate(application, request.user)
        return Response(CertificateSerializer(certificate).data, status=status.HTTP_201_CREATED)


class CertificateDownloadView(APIView):
    """PDF : l'apprenant concerné ou le formateur de la formation."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "application/pdf"): bytes})
    def get(self, request, pk):
        certificate = (
            TrainingCertificate.objects.select_related("application__training", "application__learner")
            .filter(pk=pk)
            .first()
        )
        if certificate is None or not (
            certificate.application.learner_id == request.user.pk
            or services.can_manage(request.user, certificate.application.training)
        ):
            raise NotFound("Attestation introuvable.")
        response = HttpResponse(render_certificate(certificate), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="attestation-{certificate.code}.pdf"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class CertificateVerifyView(APIView):
    """Vérification publique d'une attestation à partir de son identifiant."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "certificate_verify"

    @extend_schema(
        responses=inline_serializer(
            "CertificateVerification",
            {
                "valid": serializers.BooleanField(),
                "code": serializers.CharField(),
                "issued_at": serializers.DateTimeField(),
                "revoked_at": serializers.DateTimeField(allow_null=True),
                "learner_name": serializers.CharField(),
                "training_title": serializers.CharField(),
                "provider_name": serializers.CharField(),
                "start_date": serializers.CharField(allow_null=True),
                "end_date": serializers.CharField(allow_null=True),
                "skills": serializers.ListField(),
                "notice": serializers.CharField(),
            },
        )
    )
    def get(self, request, code):
        certificate = services.find_certificate(code)
        snap = certificate.snapshot
        return Response(
            {
                "valid": certificate.is_valid,
                "code": certificate.code,
                "issued_at": certificate.issued_at,
                "revoked_at": certificate.revoked_at,
                "learner_name": snap.get("learner_name"),
                "training_title": snap.get("training_title"),
                "provider_name": snap.get("provider_name"),
                "start_date": snap.get("start_date"),
                "end_date": snap.get("end_date"),
                "skills": snap.get("skills", []),
                "notice": CERTIFICATE_NOTICE,
            }
        )


# --------------------------------------------------------------------------
# Centres de formation et formateurs
# --------------------------------------------------------------------------
class CenterListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = CenterSerializer
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return OrganizationProfile.objects.none()
        queryset = selectors.public_centers()
        if text := (self.request.query_params.get("q") or "").strip():
            queryset = queryset.filter(organization_name__unaccent__icontains=text)
        return queryset.order_by("organization_name")


class CenterDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: CenterSerializer})
    def get(self, request, slug):
        center = selectors.public_centers().filter(slug=slug).first()
        if center is None:
            raise NotFound("Centre de formation introuvable.")
        return Response(CenterSerializer(center, context={"request": request}).data)


class MyCenterView(APIView):
    permission_classes = [IsAuthenticated, HasRole.for_roles(RoleCode.TRAINING_CENTER)]

    @extend_schema(
        responses=inline_serializer(
            "MyCenter",
            {"center": CenterSerializer(), "stats": serializers.DictField(), "members": MemberSerializer(many=True)},
        )
    )
    def get(self, request):
        center = centers.own_center(request.user)
        trainings = selectors.with_seats(selectors.base_queryset().filter(organization=center))
        members = center.members.exclude(status=OrganizationMember.Status.REMOVED).select_related(
            "user", "organization"
        )
        stats = selectors.stats(trainings)
        stats["trainers"] = center.members.filter(status=OrganizationMember.Status.ACTIVE).count()
        return Response(
            {
                "center": CenterSerializer(
                    selectors.public_centers().get(pk=center.pk), context={"request": request}
                ).data,
                "stats": stats,
                "members": MemberSerializer(members, many=True).data,
            }
        )


class CenterTrainersView(APIView):
    permission_classes = [IsAuthenticated, HasRole.for_roles(RoleCode.TRAINING_CENTER)]

    @extend_schema(
        request=InviteSerializer, responses=inline_serializer("InviteResult", {"detail": serializers.CharField()})
    )
    def post(self, request):
        serializer = InviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        centers.invite_trainer(request.user, serializer.validated_data["phone_number"])
        # Réponse identique que le numéro existe ou non : aucune fuite sur l'existence d'un compte.
        return Response(
            {"detail": "Si ce numéro correspond à un formateur, une invitation lui a été envoyée."},
            status=status.HTTP_202_ACCEPTED,
        )


class CenterTrainerDeleteView(APIView):
    permission_classes = [IsAuthenticated, HasRole.for_roles(RoleCode.TRAINING_CENTER)]

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        centers.remove_member(request.user, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyInvitationsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MemberSerializer
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return OrganizationMember.objects.none()
        return OrganizationMember.objects.filter(
            user=self.request.user, status__in=(OrganizationMember.Status.INVITED, OrganizationMember.Status.ACTIVE)
        ).select_related("organization", "user")


class InvitationResponseView(APIView):
    permission_classes = [IsAuthenticated]
    accept = True

    @extend_schema(request=None, responses={200: MemberSerializer})
    def post(self, request, pk):
        return Response(MemberSerializer(centers.respond_invitation(request.user, pk, self.accept)).data)


class TrainerPublicView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: TrainerPublicSerializer})
    def get(self, request, pk):
        profile = (
            TrainerProfile.objects.select_related("user")
            .prefetch_related("domains_of_training")
            .filter(user_id=pk, user__is_active=True)
            .first()
        )
        trainings = selectors.with_seats(
            selectors.base_queryset().filter(trainer_id=pk, status__in=(Status.PUBLISHED, Status.FULL))
        )
        if profile is None or not (trainings.exists() or profile.presentation):
            raise NotFound("Formateur introuvable.")
        professional = getattr(profile.user, "professional_profile", None)
        public_professional = professional if professional and professional.visibility_status == "PUBLISHED" else None
        return Response(
            {
                "id": str(profile.user_id),
                "name": trainer_public_name(profile.user),
                "presentation": profile.presentation,
                "teaching_years": profile.teaching_years,
                "teaching_experience": profile.teaching_experience,
                "domains": [d.name for d in profile.domains_of_training.all()],
                "formats": [dict(TrainerProfile.Format.choices).get(f, f) for f in profile.training_formats],
                "professional_slug": public_professional.slug if public_professional else None,
                "reputation": reputation(public_professional) if public_professional else None,
                "trainings": TrainingCardSerializer(trainings, many=True, context={"request": request}).data,
            }
        )
