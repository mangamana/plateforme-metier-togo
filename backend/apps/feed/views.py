"""
API du fil : /api/v1/feed/…

Lecture publique (les visiteurs non connectés voient le fil) ; publier est réservé aux professionnels,
« j'aime », enregistrer et contacter aux membres connectés. Un contenu masqué ou non publié est introuvable (404).
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination
from apps.messaging import services as messaging_services
from apps.portfolios import services as portfolio_services
from apps.portfolios.models import PortfolioItem
from apps.professions.models import Profession
from apps.profiles.views import OwnProfileMixin

from . import services
from .models import PostComment
from .serializers import ArtistSerializer, CommentSerializer, PostSerializer


class FeedPagination(StandardPagination):
    page_size = 10
    max_page_size = 30


def _data(request, pk):
    post = services.get_visible_post(pk, request.user)
    return PostSerializer(post, context={"request": request}).data


class FeedView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PostSerializer
    pagination_class = FeedPagination

    @extend_schema(
        summary="Le fil des réalisations (public)",
        parameters=[
            OpenApiParameter(name, str)
            for name in ("profession", "category", "region", "author", "q", "sort", "type", "following")
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PortfolioItem.objects.none()
        return services.feed(self.request.user, self.request.query_params)


class PostCreateView(OwnProfileMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "post_create"

    @extend_schema(
        summary="Publier une réalisation : texte + une vidéo MP4 (60 s) ou des photos",
        request=inline_serializer(
            "PostCreate",
            {
                "caption": serializers.CharField(),
                "files": serializers.ListField(child=serializers.FileField()),
                "profession": serializers.IntegerField(required=False),
                "location_text": serializers.CharField(required=False),
            },
        ),
        responses={201: PostSerializer},
    )
    def post(self, request):
        profession = None
        if value := request.data.get("profession"):
            profession = get_object_or_404(Profession.objects.filter(is_active=True), pk=value)
        item = services.create_post(
            self.get_profile(),
            request.data.get("caption", ""),
            request.FILES.getlist("files"),
            profession=profession,
            location_text=request.data.get("location_text", ""),
        )
        return Response(
            PostSerializer(
                services.annotate(PortfolioItem.objects.filter(pk=item.pk), request.user).get(),
                context={"request": request},
            ).data,
            status=status.HTTP_201_CREATED,
        )


class MyPostsView(OwnProfileMixin, ListAPIView):
    serializer_class = PostSerializer
    pagination_class = FeedPagination

    @extend_schema(summary="Mes publications (visibles, privées ou masquées)")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PortfolioItem.objects.none()
        queryset = PortfolioItem.objects.filter(profile=self.get_profile())
        return services.annotate(queryset, self.request.user).order_by("-created_at", "-id")


class SavedPostsView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PostSerializer
    pagination_class = FeedPagination

    @extend_schema(summary="Les publications que j'ai enregistrées")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PortfolioItem.objects.none()
        return services.saved_posts(self.request.user)


class PostDetailView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Une publication (public)", responses={200: PostSerializer})
    def get(self, request, pk):
        return Response(_data(request, pk))


class PostDeleteView(OwnProfileMixin, APIView):
    @extend_schema(summary="Supprimer une de mes publications", responses={204: None})
    def delete(self, request, pk):
        item = get_object_or_404(PortfolioItem, pk=pk, profile=self.get_profile())
        portfolio_services.delete_item(item)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PostToggleView(APIView):
    """POST = activer, DELETE = retirer. Répéter l'appel ne change rien (idempotent)."""

    permission_classes = [IsAuthenticated]
    kind = "like"

    @extend_schema(request=None, responses={200: PostSerializer})
    def post(self, request, pk):
        return self._apply(request, pk, True)

    @extend_schema(request=None, responses={200: PostSerializer})
    def delete(self, request, pk):
        return self._apply(request, pk, False)

    def _apply(self, request, pk, active):
        item = services.get_visible_post(pk, request.user)
        (services.set_like if self.kind == "like" else services.set_save)(request.user, item, active)
        return Response(_data(request, pk))


class PostContactView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "conversation_create"

    @extend_schema(
        summary="Écrire à l'artisan à propos d'une publication",
        request=None,
        responses={200: inline_serializer("PostConversation", {"conversation": serializers.UUIDField()})},
    )
    def post(self, request, pk):
        item = services.get_visible_post(pk, request.user)
        conversation, created = messaging_services.start_post_conversation(request.user, item)
        return Response(
            {"conversation": str(conversation.pk)}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class CommentListCreateView(ListAPIView):
    serializer_class = CommentSerializer
    pagination_class = StandardPagination
    throttle_scope = "comment_create"

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == "POST" else [AllowAny()]

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else super().get_throttles()

    @extend_schema(operation_id="feed_comments_list", summary="Commentaires d'une publication")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PostComment.objects.none()
        return services.comments_of(services.get_visible_post(self.kwargs["pk"], self.request.user))

    @extend_schema(
        operation_id="feed_comments_create",
        summary="Commenter une publication",
        request=inline_serializer("CommentCreate", {"body": serializers.CharField()}),
        responses={201: CommentSerializer},
    )
    def post(self, request, pk):
        item = services.get_visible_post(pk, request.user)
        comment = services.add_comment(request.user, item, str(request.data.get("body", "")))
        return Response(CommentSerializer(comment, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CommentDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Supprimer un commentaire (le mien, ou sur ma publication)", responses={204: None})
    def delete(self, request, pk):
        comment = get_object_or_404(PostComment.objects.select_related("item__profile"), pk=pk)
        services.delete_comment(request.user, comment)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _artist(request, profile) -> dict:
    photo = profile.profile_photo_thumbnail or profile.profile_photo
    return ArtistSerializer(
        {
            "slug": profile.slug,
            "name": profile.public_name,
            "title": profile.professional_title,
            "bio": profile.short_description,
            "photo_url": request.build_absolute_uri(photo.url) if photo else None,
            "region": profile.region.name if profile.region_id else "",
            "whatsapp": profile.whatsapp_number,
            **services.artist_stats(profile, request.user),
        }
    ).data


class ArtistView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="En-tête du profil d'un artisan (compteurs, WhatsApp)", responses={200: ArtistSerializer})
    def get(self, request, slug):
        return Response(_artist(request, services.public_artist(slug)))


class FollowView(APIView):
    """POST = suivre, DELETE = ne plus suivre."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: ArtistSerializer})
    def post(self, request, slug):
        return self._apply(request, slug, True)

    @extend_schema(request=None, responses={200: ArtistSerializer})
    def delete(self, request, slug):
        return self._apply(request, slug, False)

    def _apply(self, request, slug, followed):
        profile = services.public_artist(slug)
        services.set_follow(request.user, profile, followed)
        return Response(_artist(request, profile))
