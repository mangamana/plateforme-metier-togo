"""
API d'administration (`/api/v1/admin/…`) du Super Dashboard.

Toutes les routes exigent un administrateur de plateforme (rôle ADMIN actif ou super-utilisateur) ; les actions les plus
sensibles exigent en plus un super-utilisateur et une confirmation par mot de passe. Chaque action sensible est
journalisée (acteur, objet, motif, adresse IP si `AUDIT_STORE_IP` est activé). Les statistiques sont calculées en base.
"""

import csv
import mimetypes

from django.conf import settings
from django.db.models import Count, Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User, UserRole
from apps.accounts.roles import SUPERUSER_ONLY_ROLES
from apps.accounts.services import roles as role_services
from apps.accounts.tokens import revoke_all_tokens
from apps.billing.models import Plan, Subscription, Transaction
from apps.core.pagination import StandardPagination
from apps.domestic.models import DomesticOffer
from apps.housing.models import Property
from apps.jobs import services as job_services
from apps.jobs.models import Opportunity
from apps.locations.models import Location
from apps.marketplace.models import Listing
from apps.organizations import services as organization_services
from apps.organizations.models import OrganizationProfile
from apps.portfolios.models import PortfolioItem
from apps.professions.models import Profession, ProfessionCategory, ProfessionSpecialty, Skill
from apps.services.exceptions import InvalidTransition
from apps.training.models import Training

from . import moderation, reports, statistics, verification
from .models import AuditLog, ContentReport, PlatformSetting, VerificationDocument, VerificationRequest
from .permissions import IsPlatformAdmin, client_ip
from .services import record


class AdminAPIView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]


def paginate(request, items, serializer=None):
    paginator = StandardPagination()
    page = paginator.paginate_queryset(items, request)
    return paginator.get_paginated_response(serializer(page) if serializer else page)


def name_of(user) -> str:
    return f"{user.first_name} {user.last_name}".strip() or user.display_name or user.phone_number


def confirm_password(admin, password: str) -> None:
    """Authentification renforcée : les actions les plus sensibles exigent le mot de passe de l'administrateur."""
    if not password or not admin.check_password(password):
        raise PermissionDenied("Mot de passe de confirmation incorrect.", code="password_confirmation_failed")


# --------------------------------------------------------------------------
# Tableau de bord
# --------------------------------------------------------------------------
class DashboardView(AdminAPIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("period", str, enum=["day", "week", "month", "year"]),
            OpenApiParameter("start", str),
            OpenApiParameter("end", str),
        ],
        responses={
            200: inline_serializer(
                "AdminDashboard",
                {
                    "period": serializers.DictField(),
                    "totals": serializers.DictField(),
                    "charts": serializers.DictField(),
                    "activity": serializers.DictField(),
                },
            )
        },
    )
    def get(self, request):
        return Response(statistics.dashboard(request.query_params))


# --------------------------------------------------------------------------
# Utilisateurs
# --------------------------------------------------------------------------
def active_roles(user):
    return [
        {"code": link.role.code, "name": link.role.name}
        for link in user.user_roles.all()
        if link.status == UserRole.Status.ACTIVE
    ]


def user_row(user) -> dict:
    return {
        "id": str(user.pk),
        "phone_number": user.phone_number,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "display_name": user.display_name,
        "email": user.email,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "phone_verified": user.phone_verified,
        "date_joined": user.date_joined,
        "roles": active_roles(user),
    }


def user_detail(user) -> dict:
    history = AuditLog.objects.filter(target_type=User._meta.label, target_id=str(user.pk)).select_related("actor")[:30]
    verifs = user.verification_requests.all()[:20]
    return {
        **user_row(user),
        "email_verified": user.email_verified,
        "activity": statistics.user_activity(user),
        "verifications": [
            {
                "id": str(v.pk),
                "kind": v.kind,
                "kind_label": v.get_kind_display(),
                "status": v.status,
                "status_label": v.get_status_display(),
            }
            for v in verifs
        ],
        "history": [
            {
                "id": h.pk,
                "action": h.action,
                "actor": name_of(h.actor) if h.actor else "Système",
                "created_at": h.created_at,
                "details": h.details,
            }
            for h in history
        ],
    }


def filter_users(params):
    queryset = User.objects.prefetch_related("user_roles__role").order_by("-date_joined")
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(first_name__unaccent__icontains=text)
            | Q(last_name__unaccent__icontains=text)
            | Q(display_name__unaccent__icontains=text)
            | Q(phone_number__icontains=text)
            | Q(email__icontains=text)
        )
    if role := params.get("role"):
        queryset = queryset.filter(user_roles__role__code=role, user_roles__status=UserRole.Status.ACTIVE).distinct()
    state = params.get("status")
    if state == "active":
        queryset = queryset.filter(is_active=True)
    elif state == "suspended":
        queryset = queryset.filter(is_active=False)
    elif state == "unverified":
        queryset = queryset.filter(phone_verified=False)
    return queryset


def last_active_superuser(target) -> bool:
    return (
        target.is_superuser
        and target.is_active
        and not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=target.pk).exists()
    )


class UserListView(AdminAPIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("q", str),
            OpenApiParameter("role", str),
            OpenApiParameter("status", str, enum=["active", "suspended", "unverified"]),
        ],
        responses={200: inline_serializer("AdminUserPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        return paginate(request, filter_users(request.query_params), lambda page: [user_row(u) for u in page])


class UserDetailView(AdminAPIView):
    @extend_schema(
        operation_id="admin_user_detail",
        responses={200: inline_serializer("AdminUserDetail", {"id": serializers.CharField()})},
    )
    def get(self, request, pk):
        return Response(user_detail(get_object_or_404(User.objects.prefetch_related("user_roles__role"), pk=pk)))

    @extend_schema(
        request=inline_serializer(
            "AdminUserUpdate",
            {
                "first_name": serializers.CharField(required=False),
                "last_name": serializers.CharField(required=False),
                "display_name": serializers.CharField(required=False),
            },
        ),
        responses={200: inline_serializer("AdminUserUpdated", {"id": serializers.CharField()})},
    )
    def patch(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        changes = {}
        for field in (
            "first_name",
            "last_name",
            "display_name",
        ):  # seules informations modifiables : jamais téléphone, e-mail ni mot de passe
            if field in request.data:
                value = " ".join(str(request.data[field]).split())[:80]
                if value != getattr(target, field):
                    changes[field] = [getattr(target, field), value]
                    setattr(target, field, value)
        if changes:
            target.save(update_fields=[*changes, "updated_at"])
            record("user.updated", target=target, actor=request.user, changes=changes, ip=client_ip(request))
        return Response(user_detail(target))


class UserSuspendView(AdminAPIView):
    reactivate = False

    @extend_schema(
        request=inline_serializer("AdminReason", {"reason": serializers.CharField(required=False)}),
        responses={200: inline_serializer("AdminUserState", {"id": serializers.CharField()})},
    )
    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        reason = str(request.data.get("reason", "")).strip()
        if self.reactivate:
            if target.is_active:
                raise InvalidTransition("Ce compte est déjà actif.")
            target.is_active = True
            target.save(update_fields=["is_active", "updated_at"])
            record("user.reactivated", target=target, actor=request.user, reason=reason, ip=client_ip(request))
            return Response(user_detail(target))
        if not reason:
            raise ValidationError({"reason": ["Un motif est obligatoire pour suspendre un compte."]})
        if target.pk == request.user.pk:
            raise PermissionDenied("Vous ne pouvez pas suspendre votre propre compte.")
        if target.is_superuser and not request.user.is_superuser:
            raise PermissionDenied("Seul un super-administrateur peut suspendre un super-administrateur.")
        if last_active_superuser(target):
            raise PermissionDenied(
                "Impossible de suspendre le dernier super-administrateur actif.", code="last_superuser"
            )
        if not target.is_active:
            raise InvalidTransition("Ce compte est déjà suspendu.")
        target.is_active = False
        target.save(update_fields=["is_active", "updated_at"])
        revoke_all_tokens(target)  # déconnexion immédiate de tous les appareils
        record("user.suspended", target=target, actor=request.user, reason=reason, ip=client_ip(request))
        return Response(user_detail(target))


# --------------------------------------------------------------------------
# Rôles
# --------------------------------------------------------------------------
class RoleListView(AdminAPIView):
    @extend_schema(responses={200: inline_serializer("AdminRole", {"code": serializers.CharField()}, many=True)})
    def get(self, request):
        counts = dict(
            UserRole.objects.filter(status=UserRole.Status.ACTIVE, user__is_active=True)
            .values_list("role__code")
            .annotate(n=Count("user", distinct=True))
        )
        return Response(
            [
                {
                    "code": r.code,
                    "name": r.name,
                    "description": r.description,
                    "assignment_policy": r.assignment_policy,
                    "members": counts.get(r.code, 0),
                    "privileged": r.code in SUPERUSER_ONLY_ROLES,
                }
                for r in Role.objects.filter(is_active=True).order_by("display_order")
            ]
        )


class RoleUsersView(AdminAPIView):
    @extend_schema(responses={200: inline_serializer("AdminRoleMembers", {"results": serializers.ListField()})})
    def get(self, request, code):
        if not Role.objects.filter(code=code).exists():
            raise NotFound("Rôle introuvable.")
        return paginate(request, filter_users({"role": code}), lambda page: [user_row(u) for u in page])


class UserRoleChangeView(AdminAPIView):
    revoke = False

    @extend_schema(
        request=inline_serializer(
            "AdminRoleChange",
            {
                "role": serializers.CharField(),
                "note": serializers.CharField(required=False),
                "password": serializers.CharField(required=False),
            },
        ),
        responses={200: inline_serializer("AdminRoleChanged", {"id": serializers.CharField()})},
    )
    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        code = str(request.data.get("role", ""))
        note = str(request.data.get("note", "")).strip()
        if not note:
            raise ValidationError({"note": ["Un motif est obligatoire."]})
        privileged = code in SUPERUSER_ONLY_ROLES
        if privileged:
            if not request.user.is_superuser:
                raise PermissionDenied(
                    "Seul un super-administrateur peut gérer les rôles administratifs.", code="superuser_required"
                )
            if target.pk == request.user.pk and not self.revoke:
                raise PermissionDenied(
                    "Vous ne pouvez pas vous attribuer vous-même un rôle administratif.", code="self_assignment"
                )
            confirm_password(request.user, str(request.data.get("password", "")))
        if self.revoke:
            if code in SUPERUSER_ONLY_ROLES and not target.is_superuser:
                holders = (
                    UserRole.objects.filter(role__code=code, status=UserRole.Status.ACTIVE, user__is_active=True)
                    .exclude(user=target)
                    .exists()
                )
                if not holders and not User.objects.filter(is_superuser=True, is_active=True).exists():
                    raise PermissionDenied("Impossible de retirer le dernier administrateur actif.", code="last_admin")
            role_services.admin_revoke_role(target, code, request.user, note)
            action = "role.revoked"
        else:
            role_services.admin_assign_role(target, code, request.user, note)
            action = "role.assigned"
        record(action, target=target, actor=request.user, role=code, reason=note, ip=client_ip(request))
        target.clear_role_cache()
        return Response(user_detail(User.objects.prefetch_related("user_roles__role").get(pk=target.pk)))


# --------------------------------------------------------------------------
# Vérifications
# --------------------------------------------------------------------------
def verification_row(item: VerificationRequest, with_phone: bool = True) -> dict:
    subject = (
        item.organization.organization_name
        if item.organization_id
        else item.qualification.title
        if item.qualification_id
        else item.get_kind_display()
    )
    return {
        "id": str(item.pk),
        "kind": item.kind,
        "kind_label": item.get_kind_display(),
        "status": item.status,
        "status_label": item.get_status_display(),
        "applicant": {
            "id": str(item.applicant_id),
            "name": name_of(item.applicant),
            **({"phone_number": item.applicant.phone_number} if with_phone else {}),
        },
        "subject": subject,
        "message": item.message,
        "requested_info": item.requested_info,
        "decision_note": item.decision_note,
        "documents": [
            {
                "id": str(d.pk),
                "label": d.label,
                "original_name": d.original_name,
                "content_type": d.content_type,
                "size_bytes": d.size_bytes,
            }
            for d in item.documents.all()
        ],
        "events": [
            {
                "id": e.pk,
                "action": e.action,
                "action_label": e.get_action_display(),
                "actor": name_of(e.actor) if e.actor else "Système",
                "note": e.note,
                "created_at": e.created_at,
            }
            for e in item.events.all()
        ],
        "allowed_actions": verification.allowed_actions(item),
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def verification_queryset():
    return VerificationRequest.objects.select_related("applicant", "organization", "qualification").prefetch_related(
        "documents", "events__actor"
    )


class VerificationListView(AdminAPIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("status", str),
            OpenApiParameter("kind", str),
            OpenApiParameter("q", str),
            OpenApiParameter("id", str),
        ],
        responses={200: inline_serializer("AdminVerificationPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        queryset = verification_queryset()
        params = request.query_params
        if params.get("id"):
            queryset = queryset.filter(pk=params["id"]) if len(params["id"]) >= 32 else queryset.none()
        if params.get("status") in VerificationRequest.Status.values:
            queryset = queryset.filter(status=params["status"])
        if params.get("kind") in VerificationRequest.Kind.values:
            queryset = queryset.filter(kind=params["kind"])
        if text := (params.get("q") or "").strip():
            queryset = queryset.filter(
                Q(applicant__first_name__unaccent__icontains=text)
                | Q(applicant__last_name__unaccent__icontains=text)
                | Q(organization__organization_name__unaccent__icontains=text)
            )
        return paginate(request, queryset.order_by("created_at"), lambda page: [verification_row(v) for v in page])


class VerificationDetailView(AdminAPIView):
    @extend_schema(
        operation_id="admin_verification_detail",
        responses={200: inline_serializer("AdminVerification", {"id": serializers.CharField()})},
    )
    def get(self, request, pk):
        item = get_object_or_404(verification_queryset(), pk=pk)
        return Response(verification_row(item))


class VerificationActionView(AdminAPIView):
    action_name = ""

    @extend_schema(
        request=inline_serializer("AdminVerificationNote", {"note": serializers.CharField(required=False)}),
        responses={200: inline_serializer("AdminVerificationDone", {"id": serializers.CharField()})},
    )
    def post(self, request, pk):
        verification.admin_action(
            pk, self.action_name, request.user, str(request.data.get("note", "")), client_ip(request)
        )
        return Response(verification_row(get_object_or_404(verification_queryset(), pk=pk)))


class VerificationDocumentView(AdminAPIView):
    """Document privé d'un dossier : administrateurs uniquement (le propriétaire passe par `/verifications/…`)."""

    @extend_schema(operation_id="admin_verification_document", responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk, doc_id):
        document = get_object_or_404(VerificationDocument, pk=doc_id, request_id=pk)
        record(
            "verification.document_viewed",
            target=document.request,
            actor=request.user,
            document=document.original_name,
            ip=client_ip(request),
        )
        return file_response(document)


def file_response(document) -> FileResponse:
    response = FileResponse(
        document.file.open("rb"),
        filename=document.original_name,
        content_type=document.content_type or mimetypes.guess_type(document.file.name)[0],
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


# --------------------------------------------------------------------------
# Organisations
# --------------------------------------------------------------------------
def organization_row(org: OrganizationProfile) -> dict:
    return {
        "id": str(org.pk),
        "slug": org.slug,
        "organization_name": org.organization_name,
        "organization_type": org.organization_type,
        "type_label": org.get_organization_type_display(),
        "owner": {"id": str(org.owner_id), "name": name_of(org.owner)},
        "registration_number": org.registration_number,
        "verification_status": org.verification_status,
        "verification_label": org.get_verification_status_display(),
        "is_active": org.is_active,
        "created_at": org.created_at,
        "verifications": [
            {"id": str(v.pk), "status": v.status, "status_label": v.get_status_display(), "created_at": v.created_at}
            for v in org.verification_requests.all()
        ],
    }


class OrganizationListView(AdminAPIView):
    @extend_schema(
        parameters=[OpenApiParameter("q", str), OpenApiParameter("type", str), OpenApiParameter("status", str)],
        responses={200: inline_serializer("AdminOrganizationPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        queryset = (
            OrganizationProfile.objects.select_related("owner")
            .prefetch_related("verification_requests")
            .order_by("-created_at")
        )
        params = request.query_params
        if text := (params.get("q") or "").strip():
            queryset = queryset.filter(
                Q(organization_name__unaccent__icontains=text) | Q(owner__phone_number__icontains=text)
            )
        if params.get("type") in OrganizationProfile.OrganizationType.values:
            queryset = queryset.filter(organization_type=params["type"])
        if params.get("status") in OrganizationProfile.VerificationStatus.values:
            queryset = queryset.filter(verification_status=params["status"])
        return paginate(request, queryset, lambda page: [organization_row(o) for o in page])


class OrganizationVerificationView(AdminAPIView):
    @extend_schema(
        request=inline_serializer(
            "AdminOrganizationStatus", {"status": serializers.CharField(), "note": serializers.CharField()}
        ),
        responses={200: inline_serializer("AdminOrganization", {"id": serializers.CharField()})},
    )
    def post(self, request, pk):
        org = get_object_or_404(OrganizationProfile.objects.select_related("owner"), pk=pk)
        new_status, note = str(request.data.get("status", "")), str(request.data.get("note", "")).strip()
        if new_status not in OrganizationProfile.VerificationStatus.values:
            raise ValidationError({"status": ["Statut inconnu."]})
        if not note:
            raise ValidationError({"note": ["Un motif est obligatoire."]})
        if (
            new_status == OrganizationProfile.VerificationStatus.VERIFIED
            and not org.verification_requests.filter(status="VALIDATED").exists()
        ):
            raise ValidationError(
                {
                    "status": [
                        "Une organisation ne peut être « vérifiée » qu'après validation d'un dossier avec justificatif."
                    ]
                }
            )
        organization_services.set_verification_status(org, new_status, request.user)
        record(
            "organization.status_changed",
            target=org,
            actor=request.user,
            status=new_status,
            reason=note,
            ip=client_ip(request),
        )
        return Response(
            organization_row(OrganizationProfile.objects.prefetch_related("verification_requests").get(pk=org.pk))
        )


# --------------------------------------------------------------------------
# Modération et signalements
# --------------------------------------------------------------------------
class ModerationQueueView(AdminAPIView):
    @extend_schema(
        parameters=[OpenApiParameter("type", str), OpenApiParameter("priority", str)],
        responses={200: inline_serializer("AdminModerationPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        wanted, wanted_priority = request.query_params.get("type") or "", request.query_params.get("priority") or ""
        items: list[dict] = []
        for key, target in moderation.TARGETS.items():
            if wanted and wanted != key:
                continue
            counts = reports.target_report_counts(key)
            ids = set(counts)
            if target.pending_filter:
                for obj in target.model.objects.filter(**target.pending_filter):
                    items.append(self.item(target, obj, "PENDING_REVIEW", "NORMAL", counts.get(str(obj.pk), 0)))
                    ids.discard(str(obj.pk))
            for obj in target.model.objects.filter(pk__in=list(ids)):
                priority = "URGENT" if counts[str(obj.pk)] >= 3 else "HIGH"
                items.append(self.item(target, obj, "REPORTED", priority, counts[str(obj.pk)]))
        if wanted_priority:
            items = [i for i in items if i["priority"] == wanted_priority]
        items.sort(key=lambda i: (reports.PRIORITY_ORDER[i["priority"]], i["created_at"]))
        return paginate(request, items)

    @staticmethod
    def item(target, obj, reason: str, priority: str, report_count: int) -> dict:
        actions = [name for name in target.actions if name != "approve" or reason == "PENDING_REVIEW"]
        if reason == "PENDING_REVIEW":
            actions = [a for a in actions if a in ("approve", "refuse")]
        else:
            actions = [a for a in actions if a in ("hide", "restore")]
        return {
            "type": target.key,
            "type_label": target.label,
            "id": str(obj.pk),
            "title": target.title(obj),
            "status": target.status(obj),
            "reason": reason,
            "priority": priority,
            "reports": report_count,
            "created_at": getattr(obj, "created_at", None) or getattr(obj, "updated_at", None),
            "actions": actions,
        }


class ModerationActionView(AdminAPIView):
    @extend_schema(
        request=inline_serializer("AdminModerationReason", {"reason": serializers.CharField(required=False)}),
        responses={200: inline_serializer("AdminModerated", {"status": serializers.CharField()})},
    )
    def post(self, request, type, pk, action):
        obj = moderation.run_action(type, pk, action, request.user, str(request.data.get("reason", "")))
        record(
            f"moderation.{type}.{action}",
            target=obj,
            actor=request.user,
            reason=str(request.data.get("reason", "")),
            ip=client_ip(request),
        )
        return Response({"status": moderation.get_target(type).status(obj)})


class ModerationHistoryView(AdminAPIView):
    @extend_schema(responses={200: inline_serializer("AdminHistory", {"id": serializers.IntegerField()}, many=True)})
    def get(self, request, type, pk):
        return Response([audit_row(entry) for entry in moderation.history(type, pk)])


class ReportListView(AdminAPIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("source", str),
            OpenApiParameter("status", str),
            OpenApiParameter("category", str),
        ],
        responses={200: inline_serializer("AdminReportPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        return paginate(request, reports.collect(request.query_params))


class ReportHandleView(AdminAPIView):
    @extend_schema(
        request=inline_serializer(
            "AdminReportHandle",
            {
                "status": serializers.CharField(),
                "decision": serializers.CharField(required=False),
                "internal_comment": serializers.CharField(required=False),
                "assign_to_me": serializers.BooleanField(required=False),
            },
        ),
        responses={200: inline_serializer("AdminReportDone", {"ok": serializers.BooleanField()})},
    )
    def post(self, request, source, pk):
        data = request.data
        reports.handle(
            source,
            pk,
            request.user,
            str(data.get("status", "")),
            str(data.get("decision", "")),
            str(data.get("internal_comment", "")),
            bool(data.get("assign_to_me")),
        )
        matching = [r for r in reports.collect({"source": source}) if r["id"] == str(pk)]
        return Response(matching[0] if matching else {"ok": True})


# --------------------------------------------------------------------------
# Journal d'audit
# --------------------------------------------------------------------------
def audit_row(entry: AuditLog) -> dict:
    return {
        "id": entry.pk,
        "action": entry.action,
        "actor": name_of(entry.actor) if entry.actor else None,
        "target_type": entry.target_type,
        "target_id": entry.target_id,
        "target_label": entry.target_label,
        "details": entry.details,
        "ip_address": entry.ip_address,
        "created_at": entry.created_at,
    }


def filter_audit(params):
    queryset = AuditLog.objects.select_related("actor").order_by("-created_at")
    if text := (params.get("q") or "").strip():
        queryset = queryset.filter(
            Q(target_label__icontains=text)
            | Q(target_id__icontains=text)
            | Q(actor__first_name__icontains=text)
            | Q(actor__last_name__icontains=text)
            | Q(actor__phone_number__icontains=text)
        )
    if params.get("action"):
        queryset = queryset.filter(action__icontains=params["action"])
    if params.get("target_type"):
        queryset = queryset.filter(target_type=params["target_type"])
    if params.get("start"):
        queryset = queryset.filter(created_at__date__gte=params["start"])
    if params.get("end"):
        queryset = queryset.filter(created_at__date__lte=params["end"])
    return queryset


class AuditLogListView(AdminAPIView):
    """Lecture seule : aucune route ne permet de modifier ni d'effacer une entrée."""

    @extend_schema(
        parameters=[OpenApiParameter(n, str) for n in ("q", "action", "target_type", "start", "end")],
        responses={200: inline_serializer("AdminAuditPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        return paginate(request, filter_audit(request.query_params), lambda page: [audit_row(e) for e in page])


# --------------------------------------------------------------------------
# Référentiels
# --------------------------------------------------------------------------
CATEGORY_MODELS = {
    "categories": (ProfessionCategory, "professions"),
    "professions": (Profession, "specialties"),
    "specialties": (ProfessionSpecialty, None),
    "skills": (Skill, "profile_links"),
    "locations": (Location, "children"),
}


def category_row(model_key: str, obj) -> dict:
    model, usage_field = CATEGORY_MODELS[model_key]
    usage = getattr(obj, usage_field).count() if usage_field else 0
    extra, parent = "", ""
    if model_key == "professions":
        parent, extra = obj.category.name, ""
    elif model_key == "specialties":
        parent = obj.profession.name
    elif model_key == "skills":
        extra = obj.get_status_display()
    elif model_key == "locations":
        extra, parent = obj.get_location_type_display(), obj.parent.name if obj.parent_id else ""
    return {
        "id": obj.pk,
        "name": obj.name,
        "is_active": obj.is_active,
        "usage": usage,
        "extra": extra,
        "parent": parent,
    }


class CategoryListView(AdminAPIView):
    @extend_schema(
        parameters=[OpenApiParameter("q", str)],
        responses={200: inline_serializer("AdminCategoryPage", {"results": serializers.ListField()})},
    )
    def get(self, request, model):
        if model not in CATEGORY_MODELS:
            raise NotFound("Référentiel inconnu.")
        queryset = CATEGORY_MODELS[model][0].objects.all()
        if text := (request.query_params.get("q") or "").strip():
            queryset = queryset.filter(name__unaccent__icontains=text)
        return paginate(request, queryset.order_by("name"), lambda page: [category_row(model, o) for o in page])

    @extend_schema(
        request=inline_serializer("AdminCategoryCreate", {"name": serializers.CharField()}),
        responses={201: inline_serializer("AdminCategoryCreated", {"id": serializers.IntegerField()})},
    )
    def post(self, request, model):
        """Création : catégories professionnelles et compétences (les autres référentiels passent par Django Admin)."""
        name = " ".join(str(request.data.get("name", "")).split())
        if model not in ("categories", "skills"):
            raise ValidationError(
                {
                    "model": [
                        "Création disponible pour les catégories et les compétences ; "
                        "utilisez Django Admin pour les autres référentiels."
                    ]
                }
            )
        if len(name) < 2:
            raise ValidationError({"name": ["Nom trop court."]})
        from django.utils.text import slugify

        if model == "categories":
            if ProfessionCategory.objects.filter(name__iexact=name).exists():
                raise ValidationError({"name": ["Cette catégorie existe déjà."]})
            obj = ProfessionCategory.objects.create(name=name, slug=slugify(name))
        else:
            obj = Skill(name=name, status=Skill.Status.VALIDATED, created_by=request.user)
            try:
                obj.save()
            except Exception as exc:  # noqa: BLE001 - doublon normalisé (contrainte d'unicité)
                raise ValidationError({"name": ["Cette compétence existe déjà."]}) from exc
        record("category.created", target=obj, actor=request.user, model=model, ip=client_ip(request))
        return Response(category_row(model, obj), status=status.HTTP_201_CREATED)


class CategoryDetailView(AdminAPIView):
    @extend_schema(
        request=inline_serializer(
            "AdminCategoryUpdate",
            {"name": serializers.CharField(required=False), "is_active": serializers.BooleanField(required=False)},
        ),
        responses={200: inline_serializer("AdminCategory", {"id": serializers.IntegerField()})},
    )
    def patch(self, request, model, pk):
        if model not in CATEGORY_MODELS:
            raise NotFound("Référentiel inconnu.")
        obj = get_object_or_404(CATEGORY_MODELS[model][0], pk=pk)
        changes = {}
        if "name" in request.data:
            value = " ".join(str(request.data["name"]).split())
            if len(value) < 2:
                raise ValidationError({"name": ["Nom trop court."]})
            if value != obj.name:
                changes["name"] = [obj.name, value]
                obj.name = value
        if "is_active" in request.data:
            active = bool(request.data["is_active"])
            if active != obj.is_active:
                changes["is_active"] = [obj.is_active, active]
                obj.is_active = active  # archivage : jamais de suppression, les données existantes restent lisibles
        if changes:
            obj.save()
            record(
                "category.updated", target=obj, actor=request.user, model=model, changes=changes, ip=client_ip(request)
            )
        return Response(category_row(model, obj))


# --------------------------------------------------------------------------
# Paramètres
# --------------------------------------------------------------------------
def settings_row(setting: PlatformSetting, request=None) -> dict:
    from apps.profiles.serializers import absolute_url

    return {
        "platform_name": setting.platform_name,
        "contact_email": setting.contact_email,
        "contact_phone": setting.contact_phone,
        "public_message": setting.public_message,
        "maintenance_mode": setting.maintenance_mode,
        "maintenance_message": setting.maintenance_message,
        "require_training_approval": setting.require_training_approval,
        "require_job_approval": setting.require_job_approval,
        "logo": absolute_url(request, setting.logo) if setting.logo else None,
        "updated_at": setting.updated_at,
    }


class SettingsView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformAdmin]

    @extend_schema(responses={200: inline_serializer("AdminSettings", {"platform_name": serializers.CharField()})})
    def get(self, request):
        return Response(settings_row(PlatformSetting.load(), request))

    @extend_schema(
        request=inline_serializer("AdminSettingsUpdate", {"platform_name": serializers.CharField(required=False)}),
        responses={200: inline_serializer("AdminSettingsSaved", {"platform_name": serializers.CharField()})},
    )
    def put(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied(
                "Seul un super-administrateur peut modifier les paramètres.", code="superuser_required"
            )
        confirm_password(request.user, str(request.data.get("password", "")))
        setting = PlatformSetting.load()
        changes = {}
        for field in ("platform_name", "contact_email", "contact_phone", "public_message", "maintenance_message"):
            if field in request.data:
                value = str(request.data[field]).strip()
                if field == "platform_name" and not value:
                    raise ValidationError({"platform_name": ["Le nom est obligatoire."]})
                if value != getattr(setting, field):
                    changes[field] = [getattr(setting, field), value]
                    setattr(setting, field, value)
        for field in ("require_training_approval", "require_job_approval"):
            if field in request.data:
                value = request.data[field]
                value = None if value is None else bool(value)
                if value != getattr(setting, field):
                    changes[field] = [getattr(setting, field), value]
                    setattr(setting, field, value)
        if "maintenance_mode" in request.data and bool(request.data["maintenance_mode"]) != setting.maintenance_mode:
            changes["maintenance_mode"] = [setting.maintenance_mode, bool(request.data["maintenance_mode"])]
            setting.maintenance_mode = bool(request.data["maintenance_mode"])
        if changes:
            setting.updated_by = request.user
            setting.save()
            record("settings.updated", target=setting, actor=request.user, changes=changes, ip=client_ip(request))
        return Response(settings_row(setting, request))


class PublicSettingsView(APIView):
    """Informations publiques non sensibles (nom, contact, bandeau, maintenance) : jamais de clé secrète."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(responses={200: inline_serializer("PublicSettings", {"platform_name": serializers.CharField()})})
    def get(self, request):
        row = settings_row(PlatformSetting.load(), request)
        return Response(
            {
                key: row[key]
                for key in (
                    "platform_name",
                    "contact_email",
                    "contact_phone",
                    "public_message",
                    "maintenance_mode",
                    "maintenance_message",
                    "logo",
                )
            }
        )


# --------------------------------------------------------------------------
# Formations, offres, missions
# --------------------------------------------------------------------------
class ContentListView(AdminAPIView):
    kind = "trainings"

    @extend_schema(
        parameters=[OpenApiParameter("q", str), OpenApiParameter("status", str)],
        responses={200: inline_serializer("AdminContentPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        params = request.query_params
        if self.kind == "posts":
            queryset = PortfolioItem.objects.select_related("profile__user")
        elif self.kind == "domestic":
            queryset = DomesticOffer.objects.select_related("owner")
        elif self.kind == "housing":
            queryset = Property.objects.select_related("owner")
        elif self.kind == "marketplace":
            queryset = Listing.objects.select_related("owner")
        elif self.kind == "trainings":
            queryset = Training.objects.select_related("owner", "organization")
        else:
            queryset = Opportunity.objects.select_related("owner", "organization").filter(
                kind="JOB" if self.kind == "jobs" else "MISSION"
            )
        if text := (params.get("q") or "").strip():
            if self.kind == "domestic":  # jamais de recherche par numéro de téléphone sur ces fiches
                queryset = queryset.filter(display_name__unaccent__icontains=text)
            else:
                owner_lookup = "profile__user__phone_number" if self.kind == "posts" else "owner__phone_number"
                queryset = queryset.filter(
                    Q(title__unaccent__icontains=text) | Q(**{f"{owner_lookup}__icontains": text})
                )
        if params.get("status") and self.kind == "posts":
            queryset = queryset.filter(suspended_by_admin=params["status"] == "SUSPENDED")
        elif params.get("status"):
            queryset = queryset.filter(status=params["status"])
        key = {
            "trainings": "training",
            "marketplace": "listing",
            "housing": "property",
            "domestic": "domestic_offer",
            "posts": "portfolio_item",
        }.get(self.kind, "opportunity")
        counts = reports.target_report_counts(key)
        return paginate(request, queryset.order_by("-created_at"), lambda page: [self.row(o, counts) for o in page])

    def row(self, obj, counts) -> dict:
        path = {
            "trainings": f"/formations/{obj.pk}",
            "jobs": f"/emplois/{obj.pk}",
            "missions": f"/missions/{obj.pk}",
            "marketplace": f"/marketplace/{obj.pk}",
            "housing": f"/logements/{obj.pk}",
            "domestic": f"/domestiques/{obj.pk}",
            "posts": f"/publications/{obj.pk}",
        }[self.kind]
        if self.kind == "posts":
            return {
                "id": str(obj.pk),
                "title": obj.title,
                "owner": obj.profile.public_name,
                "status": "SUSPENDED" if obj.suspended_by_admin else "PUBLISHED",
                "status_label": "Masquée" if obj.suspended_by_admin else "Visible",
                "created_at": obj.created_at,
                "reports": counts.get(str(obj.pk), 0),
                "suspended_by_admin": obj.suspended_by_admin,
                "detail_path": path,
            }
        return {
            "id": str(obj.pk),
            "title": obj.display_name if self.kind == "domestic" else obj.title,
            "owner": {
                "trainings": lambda: obj.provider_name,
                "marketplace": lambda: name_of(obj.owner),
                "housing": lambda: name_of(obj.owner),
                "domestic": lambda: name_of(obj.owner),
            }.get(self.kind, lambda: job_services.poster_name(obj))(),
            "status": obj.status,
            "status_label": obj.get_status_display(),
            "created_at": obj.created_at,
            "reports": counts.get(str(obj.pk), 0),
            "suspended_by_admin": bool(getattr(obj, "suspended_by_admin", False)),
            "detail_path": path,
        }


class ContentActionView(AdminAPIView):
    kind = "trainings"

    @extend_schema(
        request=inline_serializer("AdminContentReason", {"reason": serializers.CharField(required=False)}),
        responses={200: inline_serializer("AdminContentDone", {"id": serializers.CharField()})},
    )
    def post(self, request, pk, action):
        key = {
            "trainings": "training",
            "marketplace": "listing",
            "housing": "property",
            "domestic": "domestic_offer",
            "posts": "portfolio_item",
        }.get(self.kind, "opportunity")
        mapped = {"suspend": "hide", "restore": "restore"}.get(action)
        if mapped is None:
            raise ValidationError({"action": ["Action inconnue."]})
        reason = str(request.data.get("reason", "")).strip()
        obj = moderation.run_action(key, pk, mapped, request.user, reason)
        record(f"{key}.{action}", target=obj, actor=request.user, reason=reason, ip=client_ip(request))
        status_value = ("SUSPENDED" if obj.suspended_by_admin else "PUBLISHED") if self.kind == "posts" else obj.status
        return Response({"id": str(obj.pk), "status": status_value})


# --------------------------------------------------------------------------
# Exports CSV (données minimales, jamais de coordonnées personnelles)
# --------------------------------------------------------------------------
class ExportView(AdminAPIView):
    @extend_schema(
        parameters=[OpenApiParameter("period", str), OpenApiParameter("start", str), OpenApiParameter("end", str)],
        responses={(200, "text/csv"): bytes},
    )
    def get(self, request, name):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="artimets-{name}.csv"'
        response["Cache-Control"] = "private, no-store"
        writer = csv.writer(response)
        granularity, start, end = statistics.resolve_period(request.query_params)
        if name == "registrations":
            writer.writerow(["date", "inscriptions"])
            for point in statistics.series(User.objects.all(), "date_joined", granularity, start, end):
                writer.writerow([point["date"], point["count"]])
        elif name in ("opportunities", "trainings"):
            model = Opportunity if name == "opportunities" else Training
            writer.writerow(["date", "creations"])
            for point in statistics.series(
                model.objects.exclude(status="DRAFT"), "created_at", granularity, start, end
            ):
                writer.writerow([point["date"], point["count"]])
        elif name == "users":
            if not request.user.is_superuser:
                raise PermissionDenied(
                    "L'export des comptes est réservé aux super-administrateurs.", code="superuser_required"
                )
            writer.writerow(["identifiant_anonyme", "roles", "actif", "telephone_verifie", "date_inscription"])
            for user in filter_users({}).iterator(chunk_size=500):
                roles = "|".join(r["code"] for r in active_roles(user))
                writer.writerow(
                    [
                        str(user.pk)[:8],
                        roles,
                        int(user.is_active),
                        int(user.phone_verified),
                        user.date_joined.date().isoformat(),
                    ]
                )
        elif name == "audit":
            if not request.user.is_superuser:
                raise PermissionDenied(
                    "L'export du journal est réservé aux super-administrateurs.", code="superuser_required"
                )
            writer.writerow(["date", "administrateur", "action", "cible", "motif"])
            for entry in filter_audit(request.query_params)[:5000]:
                writer.writerow(
                    [
                        entry.created_at.isoformat(),
                        name_of(entry.actor) if entry.actor else "",
                        entry.action,
                        entry.target_label,
                        entry.details.get("reason", ""),
                    ]
                )
        else:
            raise NotFound("Export inconnu.")
        record(
            "export.downloaded", target=PlatformSetting.load(), actor=request.user, export=name, ip=client_ip(request)
        )
        return response


# --------------------------------------------------------------------------
# Côté utilisateur : vérifications et signalements génériques
# --------------------------------------------------------------------------
class MyVerificationsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: inline_serializer("MyVerifications", {"id": serializers.CharField()}, many=True)})
    def get(self, request):
        items = verification_queryset().filter(applicant=request.user).order_by("-created_at")
        return Response([verification_row(v, with_phone=False) for v in items])

    @extend_schema(
        request=inline_serializer(
            "VerificationCreate",
            {
                "kind": serializers.CharField(),
                "message": serializers.CharField(required=False),
                "organization": serializers.CharField(required=False),
                "qualification": serializers.IntegerField(required=False),
            },
        ),
        responses={201: inline_serializer("VerificationCreated", {"id": serializers.CharField()})},
    )
    def post(self, request):
        data = request.data
        item = verification.create_request(
            request.user,
            str(data.get("kind", "")),
            str(data.get("message", ""))[:1000],
            data.get("organization"),
            data.get("qualification"),
        )
        return Response(
            verification_row(verification_queryset().get(pk=item.pk), with_phone=False), status=status.HTTP_201_CREATED
        )


class MyVerificationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: inline_serializer("MyVerification", {"id": serializers.CharField()})})
    def get(self, request, pk):
        return Response(
            verification_row(
                get_object_or_404(verification_queryset(), pk=pk, applicant=request.user), with_phone=False
            )
        )


class MyVerificationDocumentsView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        operation_id="verification_document_upload",
        request=inline_serializer(
            "VerificationDocumentUpload",
            {"file": serializers.FileField(), "label": serializers.CharField(required=False)},
        ),
        responses={201: inline_serializer("VerificationDocument", {"id": serializers.CharField()})},
    )
    def post(self, request, pk):
        item = verification.get_own(request.user, pk)
        document = verification.add_document(
            item, request.user, request.FILES.get("file"), str(request.data.get("label", ""))
        )
        return Response(
            {"id": str(document.pk), "original_name": document.original_name}, status=status.HTTP_201_CREATED
        )


class MyVerificationDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id="verification_document_download", responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk, doc_id):
        item = verification.get_own(request.user, pk)
        return file_response(get_object_or_404(VerificationDocument, pk=doc_id, request=item))


class MyVerificationRespondView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=inline_serializer("VerificationRespond", {"message": serializers.CharField(required=False)}),
        responses={200: inline_serializer("VerificationResponded", {"id": serializers.CharField()})},
    )
    def post(self, request, pk):
        item = verification.respond(
            verification.get_own(request.user, pk), request.user, str(request.data.get("message", ""))
        )
        return Response(verification_row(verification_queryset().get(pk=item.pk), with_phone=False))


class ReportCreateView(APIView):
    """Signalement d'un contenu par un utilisateur connecté ; le suivi est visible de son seul auteur."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "abuse_report"

    def get_throttles(self):
        from rest_framework.throttling import ScopedRateThrottle

        return [ScopedRateThrottle()] if self.request.method == "POST" else []

    @extend_schema(
        request=inline_serializer(
            "ContentReportCreate",
            {
                "target_type": serializers.CharField(),
                "target_id": serializers.CharField(),
                "category": serializers.ChoiceField(choices=ContentReport.Category.choices),
                "description": serializers.CharField(required=False),
            },
        ),
        responses={201: inline_serializer("ReportCreated", {"detail": serializers.CharField()})},
    )
    def post(self, request):
        data = request.data
        category = str(data.get("category", ""))
        if category not in ContentReport.Category.values:
            raise ValidationError({"category": ["Catégorie inconnue."]})
        reports.submit(
            request.user,
            str(data.get("target_type", "")),
            str(data.get("target_id", "")),
            category,
            str(data.get("description", ""))[:1000],
        )
        return Response(
            {"detail": "Merci, votre signalement sera examiné par l'administration."}, status=status.HTTP_201_CREATED
        )

    @extend_schema(responses={200: inline_serializer("MyReports", {"id": serializers.CharField()}, many=True)})
    def get(self, request):
        return Response(
            [
                {
                    "id": str(r.pk),
                    "target_label": r.target_label,
                    "category_label": r.get_category_display(),
                    "status": r.status,
                    "created_at": r.created_at,
                }
                for r in reports.reports_of(request.user)
            ]
        )


__all__ = ["settings"]


# --------------------------------------------------------------------------
# Abonnements et transactions (phase 8)
# --------------------------------------------------------------------------
def plan_row(plan: Plan) -> dict:
    return {
        "id": plan.pk,
        "code": plan.code,
        "name": plan.name,
        "description": plan.description,
        "features": plan.features,
        "price": plan.price,
        "duration_days": plan.duration_days,
        "audience": plan.audience,
        "display_order": plan.display_order,
        "is_active": plan.is_active,
        "subscribers": plan.subscriptions.filter(status=Subscription.Status.ACTIVE).count(),
    }


PLAN_FIELDS = {
    "name": (str, 80),
    "description": (str, 400),
    "features": (str, 1500),
    "audience": (str, 20),
}


def apply_plan(plan: Plan, data, creating: bool) -> dict:
    """Valide et applique les champs d'une formule ; renvoie les changements (pour le journal d'audit)."""
    changes: dict = {}
    for field, (_kind, limit) in PLAN_FIELDS.items():
        if field in data:
            value = str(data[field]).strip()[:limit]
            if field == "name" and len(value) < 2:
                raise ValidationError({"name": ["Nom trop court."]})
            if value != getattr(plan, field):
                changes[field] = [getattr(plan, field), value]
                setattr(plan, field, value)
    for field, low, high in (("price", 0, 50_000_000), ("duration_days", 1, 3650), ("display_order", 0, 1000)):
        if field in data:
            try:
                value = int(data[field])
            except (TypeError, ValueError) as exc:
                raise ValidationError({field: ["Nombre entier attendu."]}) from exc
            if not low <= value <= high:
                raise ValidationError({field: [f"Valeur comprise entre {low} et {high}."]})
            if value != getattr(plan, field):
                changes[field] = [getattr(plan, field), value]
                setattr(plan, field, value)
    if "is_active" in data and bool(data["is_active"]) != plan.is_active:
        changes["is_active"] = [plan.is_active, bool(data["is_active"])]
        plan.is_active = bool(data["is_active"])
    return changes


class PlanListView(AdminAPIView):
    @extend_schema(responses={200: inline_serializer("AdminPlanPage", {"results": serializers.ListField()})})
    def get(self, request):
        return paginate(request, Plan.objects.all(), lambda page: [plan_row(p) for p in page])

    @extend_schema(
        request=inline_serializer(
            "AdminPlanCreate", {"code": serializers.CharField(), "name": serializers.CharField()}
        ),
        responses={201: inline_serializer("AdminPlanCreated", {"id": serializers.IntegerField()})},
    )
    def post(self, request):
        from django.utils.text import slugify

        code = slugify(str(request.data.get("code", "")))[:40]
        if len(code) < 2:
            raise ValidationError({"code": ["Code obligatoire (lettres, chiffres, tirets)."]})
        if Plan.objects.filter(code=code).exists():
            raise ValidationError({"code": ["Ce code existe déjà."]})
        plan = Plan(code=code)
        apply_plan(plan, request.data, creating=True)
        if not plan.name:
            raise ValidationError({"name": ["Nom obligatoire."]})
        plan.save()
        record("plan.created", target=plan, actor=request.user, code=code, price=plan.price, ip=client_ip(request))
        return Response(plan_row(plan), status=status.HTTP_201_CREATED)


class PlanDetailView(AdminAPIView):
    @extend_schema(
        request=inline_serializer("AdminPlanUpdate", {"name": serializers.CharField(required=False)}),
        responses={200: inline_serializer("AdminPlan", {"id": serializers.IntegerField()})},
    )
    def patch(self, request, pk):
        plan = get_object_or_404(Plan, pk=pk)
        changes = apply_plan(plan, request.data, creating=False)
        if changes:
            plan.save()
            record("plan.updated", target=plan, actor=request.user, changes=changes, ip=client_ip(request))
        return Response(plan_row(plan))


class TransactionAdminListView(AdminAPIView):
    """Lecture seule : l'administration ne crée ni ne règle aucune transaction."""

    @extend_schema(
        parameters=[OpenApiParameter("status", str), OpenApiParameter("q", str)],
        responses={200: inline_serializer("AdminTransactionPage", {"results": serializers.ListField()})},
    )
    def get(self, request):
        queryset = Transaction.objects.select_related("user", "plan")
        if request.query_params.get("status") in Transaction.Status.values:
            queryset = queryset.filter(status=request.query_params["status"])
        if text := (request.query_params.get("q") or "").strip():
            queryset = queryset.filter(Q(reference__icontains=text) | Q(user__last_name__unaccent__icontains=text))
        return paginate(
            request,
            queryset,
            lambda page: [
                {
                    "id": str(t.pk),
                    "reference": t.reference,
                    "user": name_of(t.user),
                    "plan": t.plan.name,
                    "amount": t.amount,
                    "currency": t.currency,
                    "status": t.status,
                    "status_label": t.get_status_display(),
                    "provider": t.provider,
                    "is_test": t.is_test,
                    "created_at": t.created_at,
                    "settled_at": t.settled_at,
                }
                for t in page
            ],
        )
