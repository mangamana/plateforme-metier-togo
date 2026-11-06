"""
API Emploi et missions. Les droits sont contrôlés par `services` (offre ou candidature hors périmètre → 404) ;
les vues lisent les entrées, appellent les services et sérialisent.
"""

import mimetypes

from django.db import transaction
from django.http import FileResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import HasRole
from apps.accounts.roles import RoleCode
from apps.organizations.models import OrganizationProfile
from apps.profiles.serializers import AvailabilitySerializer
from apps.profiles.services import get_own_profile, update_availability

from . import selectors, services
from .models import Interview, JobApplication, Opportunity
from .serializers import (
    ApplyInputSerializer,
    AvailableProfessionalSerializer,
    InterviewCreateSerializer,
    InterviewResponseSerializer,
    InterviewSerializer,
    JobApplicationSerializer,
    JobCancelSerializer,
    JobDecisionSerializer,
    ManagedOpportunitySerializer,
    NoteSerializer,
    OpportunityCardSerializer,
    OpportunityDetailSerializer,
    OpportunityWriteSerializer,
    RecruiterApplicationSerializer,
    RecruiterPublicSerializer,
)

Status = Opportunity.Status
Kind = Opportunity.Kind
CATALOG_PARAMETERS = [
    OpenApiParameter("q", str, description="Mot-clé (titre, description, métier, compétence, organisation)"),
    OpenApiParameter("category", int),
    OpenApiParameter("profession", int),
    OpenApiParameter("skill", int),
    OpenApiParameter("opportunity_type", str, enum=Opportunity.OpportunityType.values),
    OpenApiParameter("work_mode", str, enum=Opportunity.WorkMode.values),
    OpenApiParameter("remote", bool),
    OpenApiParameter("experience", str, enum=Opportunity.Experience.values),
    OpenApiParameter("urgent", bool),
    OpenApiParameter("region", int, description="Région, préfecture ou commune (inclut les localités enfants)"),
    OpenApiParameter("commune", int),
    OpenApiParameter("compensation_min", int),
    OpenApiParameter("compensation_max", int),
    OpenApiParameter("published_after", str),
    OpenApiParameter("organization", str),
    OpenApiParameter("ordering", str, enum=list(selectors.ORDERINGS)),
]


def get_opportunity(pk, user=None) -> Opportunity:
    """Offre visible : publique (publiée, pourvue, expirée) ou gérée par l'utilisateur ; sinon 404."""
    opportunity = selectors.with_counts(selectors.base_queryset()).filter(pk=pk).first()
    if opportunity is None:
        raise NotFound("Offre introuvable.")
    if user is not None and user.is_authenticated and services.can_manage(user, opportunity):
        return opportunity
    if opportunity.status not in selectors.PUBLIC_DETAIL_STATUSES:
        raise NotFound("Offre introuvable.")
    return opportunity


def managed(pk, user) -> Opportunity:
    opportunity = selectors.with_counts(selectors.base_queryset()).filter(pk=pk).first()
    if opportunity is None:
        raise NotFound("Offre introuvable.")
    services.require_manage(user, opportunity)
    return opportunity


def managed_payload(request, opportunity) -> dict:
    fresh = selectors.with_counts(selectors.base_queryset()).get(pk=opportunity.pk)
    return ManagedOpportunitySerializer(fresh, context={"request": request}).data


def get_application(pk, user) -> JobApplication:
    """Candidature visible du candidat ou du recruteur de l'offre ; sinon 404."""
    application = (
        JobApplication.objects.select_related("opportunity", "opportunity__organization", "applicant")
        .prefetch_related("interviews")
        .filter(pk=pk)
        .first()
    )
    if application is None or not (
        application.applicant_id == user.pk or services.can_manage(user, application.opportunity)
    ):
        raise NotFound("Candidature introuvable.")
    return application


def application_payload(request, application) -> dict:
    serializer = (
        RecruiterApplicationSerializer
        if services.can_manage(request.user, application.opportunity)
        else JobApplicationSerializer
    )
    return serializer(application, context={"request": request}).data


class RecruiterRole(HasRole.for_roles(RoleCode.RECRUITER)):
    message = "Le rôle Entreprise / recruteur est nécessaire (validé par l'administration)."


# --------------------------------------------------------------------------
# Catalogue et gestion
# --------------------------------------------------------------------------
class OpportunityListCreateView(generics.ListCreateAPIView):
    """GET : catalogue public. POST : publier une offre (emploi : recruteur ; mission : tout utilisateur vérifié)."""

    serializer_class = OpportunityCardSerializer
    filter_backends = []
    kind = Kind.JOB
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "job_create"

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "POST" else [AllowAny()]

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "POST" else []

    @extend_schema(parameters=CATALOG_PARAMETERS)
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Opportunity.objects.none()
        return selectors.public_catalog(self.request.query_params, self.kind)

    @extend_schema(request=OpportunityWriteSerializer, responses={201: ManagedOpportunitySerializer})
    def post(self, request, *args, **kwargs):
        serializer = OpportunityWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        as_organization = data.pop("as_organization", False)
        is_mission = data["opportunity_type"] in Opportunity.MISSION_TYPES
        if is_mission != (self.kind == Kind.MISSION):
            raise serializers.ValidationError({"opportunity_type": ["Ce type n'appartient pas à cette rubrique."]})
        with transaction.atomic():
            opportunity = services.create_opportunity(request.user, data, as_organization=as_organization)
        return Response(managed_payload(request, opportunity), status=status.HTTP_201_CREATED)


class MyOpportunitiesView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ManagedOpportunitySerializer
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Opportunity.objects.none()
        queryset = selectors.managed(self.request.user)
        params = self.request.query_params
        if params.get("status") in Opportunity.Status.values:
            queryset = queryset.filter(status=params["status"])
        if params.get("kind") in Opportunity.Kind.values:
            queryset = queryset.filter(kind=params["kind"])
        return queryset.order_by("-created_at")


class MyStatsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=inline_serializer(
            "RecruitmentStats",
            {
                "published_offers": serializers.IntegerField(),
                "total_offers": serializers.IntegerField(),
                "applications": serializers.IntegerField(),
                "pending_applications": serializers.IntegerField(),
                "shortlisted": serializers.IntegerField(),
                "accepted": serializers.IntegerField(),
                "upcoming_interviews": serializers.IntegerField(),
                "filled_offers": serializers.IntegerField(),
            },
        )
    )
    def get(self, request):
        return Response(selectors.stats(selectors.managed(request.user)))


class OpportunityDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: OpportunityDetailSerializer})
    def get(self, request, pk):
        opportunity = get_opportunity(pk, request.user)
        if request.user.is_authenticated and services.can_manage(request.user, opportunity):
            return Response(managed_payload(request, opportunity))
        return Response(OpportunityDetailSerializer(opportunity, context={"request": request}).data)

    @extend_schema(request=OpportunityWriteSerializer, responses={200: ManagedOpportunitySerializer})
    def patch(self, request, pk):
        if not request.user.is_authenticated:
            raise PermissionDenied("Connexion requise.")
        opportunity = managed(pk, request.user)
        serializer = OpportunityWriteSerializer(opportunity, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("as_organization", None)
        services.update_opportunity(opportunity, request.user, data)
        return Response(managed_payload(request, opportunity))

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        if not request.user.is_authenticated:
            raise PermissionDenied("Connexion requise.")
        services.delete_opportunity(managed(pk, request.user), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class OpportunityActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=JobCancelSerializer, responses={200: ManagedOpportunitySerializer})
    def post(self, request, pk):
        opportunity = managed(pk, request.user)
        if self.action_name == "cancel":
            data = JobCancelSerializer(data=request.data)
            data.is_valid(raise_exception=True)
            services.cancel(opportunity, request.user, data.validated_data["reason"])
        else:
            getattr(services, self.action_name)(opportunity, request.user)
        return Response(managed_payload(request, opportunity))


# --------------------------------------------------------------------------
# Candidatures
# --------------------------------------------------------------------------
class OpportunityApplicationsView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    throttle_scope = "job_apply"

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=JobApplication.Status.values), OpenApiParameter("q", str)],
        responses={200: RecruiterApplicationSerializer(many=True)},
    )
    def get(self, request, pk):
        opportunity = managed(pk, request.user)
        queryset = opportunity.applications.select_related(
            "applicant", "opportunity", "opportunity__organization"
        ).prefetch_related("interviews")
        params = request.query_params
        if params.get("status") in JobApplication.Status.values:
            queryset = queryset.filter(status=params["status"])
        if text := (params.get("q") or "").strip():
            queryset = queryset.filter(applicant__first_name__unaccent__icontains=text) | queryset.filter(
                applicant__last_name__unaccent__icontains=text
            )
        return Response(
            RecruiterApplicationSerializer(
                queryset.order_by("-created_at"), many=True, context={"request": request}
            ).data
        )

    @extend_schema(
        request=inline_serializer(
            "ApplyRequest",
            {"message": serializers.CharField(required=False), "cv": serializers.FileField(required=False)},
        ),
        responses={201: JobApplicationSerializer},
    )
    def post(self, request, pk):
        opportunity = get_opportunity(pk, request.user)
        serializer = ApplyInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = services.apply(
            request.user, opportunity, dict(serializer.validated_data), request.FILES.get("cv")
        )
        return Response(
            JobApplicationSerializer(application, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class MyApplicationsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = JobApplicationSerializer
    filter_backends = []
    kind = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return JobApplication.objects.none()
        queryset = (
            JobApplication.objects.filter(applicant=self.request.user)
            .select_related("opportunity", "opportunity__organization", "opportunity__owner")
            .prefetch_related("interviews")
        )
        if self.kind:
            queryset = queryset.filter(opportunity__kind=self.kind)
        if self.request.query_params.get("status") in JobApplication.Status.values:
            queryset = queryset.filter(status=self.request.query_params["status"])
        return queryset.order_by("-created_at")


class ApplicationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: RecruiterApplicationSerializer})
    def get(self, request, pk):
        return Response(application_payload(request, get_application(pk, request.user)))


class ApplicationActionView(APIView):
    permission_classes = [IsAuthenticated]
    action_name = ""

    @extend_schema(request=JobDecisionSerializer, responses={200: RecruiterApplicationSerializer})
    def post(self, request, pk):
        application = get_application(pk, request.user)
        if self.action_name == "withdraw":
            services.withdraw(application, request.user)
        else:
            serializer = JobDecisionSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            services.decide(application, request.user, self.action_name, serializer.validated_data["message"])
        return Response(application_payload(request, get_application(pk, request.user)))


class ApplicationNoteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=NoteSerializer, responses={200: RecruiterApplicationSerializer})
    def patch(self, request, pk):
        application = get_application(pk, request.user)
        serializer = NoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_note(application, request.user, serializer.validated_data["recruiter_note"])
        return Response(application_payload(request, application))


class ApplicationCvView(APIView):
    """CV joint : le candidat et le recruteur de l'offre uniquement (stockage privé)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk):
        application = get_application(pk, request.user)
        if not application.cv_file:
            raise NotFound("Aucun CV joint à cette candidature.")
        response = FileResponse(
            application.cv_file.open("rb"),
            filename=application.cv_name or "cv",
            content_type=application.cv_content_type or mimetypes.guess_type(application.cv_file.name)[0],
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response


# --------------------------------------------------------------------------
# Entretiens
# --------------------------------------------------------------------------
def get_interview(pk, user) -> Interview:
    interview = (
        Interview.objects.select_related("application", "application__opportunity", "application__applicant")
        .filter(pk=pk)
        .first()
    )
    if interview is None:
        raise NotFound("Entretien introuvable.")
    application = interview.application
    if not (application.applicant_id == user.pk or services.can_manage(user, application.opportunity)):
        raise NotFound("Entretien introuvable.")
    return interview


class InterviewListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = InterviewSerializer
    filter_backends = []

    @extend_schema(
        parameters=[
            OpenApiParameter("role", str, enum=["candidate", "recruiter"]),
            OpenApiParameter("application", str),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Interview.objects.none()
        from django.db.models import Q

        user, params = self.request.user, self.request.query_params
        base = Interview.objects.select_related("application", "application__opportunity", "application__applicant")
        if params.get("role") == "recruiter":
            queryset = base.filter(
                Q(application__opportunity__owner=user) | Q(application__opportunity__organization__owner=user)
            )
        else:
            queryset = base.filter(application__applicant=user)
        if params.get("application"):
            queryset = queryset.filter(application_id=params["application"])
        return queryset.order_by("scheduled_at")

    @extend_schema(request=InterviewCreateSerializer, responses={201: InterviewSerializer})
    def post(self, request, *args, **kwargs):
        serializer = InterviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        application = get_application(data.pop("application"), request.user)
        interview = services.propose_interview(application, request.user, data)
        return Response(
            InterviewSerializer(interview, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class InterviewRespondView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=InterviewResponseSerializer, responses={200: InterviewSerializer})
    def post(self, request, pk):
        interview = get_interview(pk, request.user)
        serializer = InterviewResponseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.respond_interview(
            interview, request.user, serializer.validated_data["action"], serializer.validated_data["message"]
        )
        return Response(InterviewSerializer(interview, context={"request": request}).data)


class InterviewCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: InterviewSerializer})
    def post(self, request, pk):
        interview = get_interview(pk, request.user)
        services.cancel_interview(interview, request.user)
        return Response(InterviewSerializer(interview, context={"request": request}).data)


# --------------------------------------------------------------------------
# Disponibilité, recruteurs
# --------------------------------------------------------------------------
class MyAvailabilityView(APIView):
    """Disponibilité du professionnel connecté (même donnée que `/profiles/me/availability/`)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: AvailabilitySerializer})
    def get(self, request):
        return Response(AvailabilitySerializer(get_own_profile(request.user)).data)

    @extend_schema(request=AvailabilitySerializer, responses={200: AvailabilitySerializer})
    def put(self, request):
        profile = get_own_profile(request.user)
        serializer = AvailabilitySerializer(profile, data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = update_availability(profile, dict(serializer.validated_data))
        return Response(AvailabilitySerializer(profile).data)


class AvailableProfessionalsView(generics.ListAPIView):
    """Recherche de professionnels par disponibilité : réservée aux recruteurs, données publiques uniquement."""

    permission_classes = [IsAuthenticated, RecruiterRole]
    serializer_class = AvailableProfessionalSerializer
    filter_backends = []

    @extend_schema(
        parameters=[
            OpenApiParameter("availability", str, description="Statuts séparés par des virgules"),
            OpenApiParameter("available_by", str, description="Date : disponible au plus tard ce jour-là"),
            OpenApiParameter("profession", int),
            OpenApiParameter("skill", int),
            OpenApiParameter("region", int),
            OpenApiParameter("q", str),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            from apps.profiles.models import ProfessionalProfile

            return ProfessionalProfile.objects.none()
        return selectors.professionals(self.request.query_params)


class RecruiterPublicView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        responses=inline_serializer(
            "RecruiterPage", {"recruiter": RecruiterPublicSerializer(), "offers": OpportunityCardSerializer(many=True)}
        )
    )
    def get(self, request, slug):
        organization = OrganizationProfile.objects.filter(slug=slug, is_active=True).select_related("location").first()
        if organization is None:
            raise NotFound("Recruteur introuvable.")
        offers = (
            selectors.base_queryset()
            .filter(organization=organization, status=Status.PUBLISHED)
            .order_by("-published_at")
        )
        return Response(
            {
                "recruiter": RecruiterPublicSerializer(organization, context={"request": request}).data,
                "offers": OpportunityCardSerializer(offers, many=True, context={"request": request}).data,
            }
        )
