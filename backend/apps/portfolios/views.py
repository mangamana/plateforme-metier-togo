"""
API du portfolio : /api/v1/profiles/me/portfolio/…

Réservée au titulaire du profil (rôle PROFESSIONAL). Les réalisations d'un autre
professionnel renvoient 404. Le public voit les réalisations publiques via le profil public.
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.profiles.completion import refresh_completion
from apps.profiles.views import OwnProfileMixin

from . import services
from .models import PortfolioItem, PortfolioMedia
from .serializers import PortfolioItemSerializer, PortfolioItemWriteSerializer, PortfolioMediaSerializer


class PortfolioMixin(OwnProfileMixin):
    def get_item(self, pk) -> PortfolioItem:
        return get_object_or_404(PortfolioItem.objects.prefetch_related("media"), pk=pk, profile=self.get_profile())

    def item_response(self, item, status_code=status.HTTP_200_OK):
        item = PortfolioItem.objects.prefetch_related("media").get(pk=item.pk)
        return Response(PortfolioItemSerializer(item, context={"request": self.request}).data, status=status_code)


class PortfolioListCreateView(PortfolioMixin, APIView):
    @extend_schema(
        summary="Mes réalisations (publiques et privées)", responses={200: PortfolioItemSerializer(many=True)}
    )
    def get(self, request):
        items = (
            self.get_profile()
            .portfolio_items.select_related("profession", "category", "location")
            .prefetch_related("media")
        )
        return Response(PortfolioItemSerializer(items, many=True, context={"request": request}).data)

    @extend_schema(
        summary="Ajouter une réalisation (les médias s'ajoutent ensuite)",
        request=PortfolioItemWriteSerializer,
        responses={201: PortfolioItemSerializer},
    )
    def post(self, request):
        profile = self.get_profile()
        services.check_item_limit(profile)
        serializer = PortfolioItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save(profile=profile, sort_order=profile.portfolio_items.count())
        refresh_completion(profile)
        return self.item_response(item, status.HTTP_201_CREATED)


class PortfolioDetailView(PortfolioMixin, APIView):
    @extend_schema(summary="Une de mes réalisations", responses={200: PortfolioItemSerializer})
    def get(self, request, pk):
        return self.item_response(self.get_item(pk))

    @extend_schema(
        summary="Modifier une réalisation",
        request=PortfolioItemWriteSerializer,
        responses={200: PortfolioItemSerializer},
    )
    def patch(self, request, pk):
        item = self.get_item(pk)
        serializer = PortfolioItemWriteSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        refresh_completion(item.profile)
        return self.item_response(item)

    @extend_schema(summary="Supprimer une réalisation et ses médias", responses={204: None})
    def delete(self, request, pk):
        services.delete_item(self.get_item(pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PortfolioMediaUploadView(PortfolioMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "media_upload"

    @extend_schema(
        summary="Ajouter une image (JPG, PNG, WebP) ou une vidéo MP4 à une réalisation",
        request=inline_serializer(
            "MediaUpload", {"file": serializers.FileField(), "caption": serializers.CharField(required=False)}
        ),
        responses={201: PortfolioMediaSerializer},
    )
    def post(self, request, pk):
        item = self.get_item(pk)
        media = services.add_media(item, request.FILES.get("file"), (request.data.get("caption") or "")[:200])
        return Response(
            PortfolioMediaSerializer(media, context={"request": request}).data, status=status.HTTP_201_CREATED
        )


class PortfolioMediaDetailView(PortfolioMixin, APIView):
    @extend_schema(summary="Supprimer un média", responses={204: None})
    def delete(self, request, pk, media_id):
        item = self.get_item(pk)
        services.delete_media(get_object_or_404(PortfolioMedia, pk=media_id, item=item))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PortfolioSetCoverView(PortfolioMixin, APIView):
    @extend_schema(summary="Définir l'image principale", request=None, responses={200: PortfolioItemSerializer})
    def post(self, request, pk, media_id):
        item = self.get_item(pk)
        services.set_cover(item, get_object_or_404(PortfolioMedia, pk=media_id, item=item))
        return self.item_response(item)


class PortfolioReorderView(PortfolioMixin, APIView):
    @extend_schema(
        summary="Réordonner les réalisations",
        request=inline_serializer("PortfolioReorder", {"ids": serializers.ListField(child=serializers.UUIDField())}),
        responses={204: None},
    )
    def post(self, request):
        ids = request.data.get("ids")
        if not isinstance(ids, list):
            return Response({"code": "validation_error", "message": "Liste « ids » attendue."}, status=400)
        services.reorder(self.get_profile(), ids)
        return Response(status=status.HTTP_204_NO_CONTENT)
