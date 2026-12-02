"""
Fil de réalisations (phase 10). Une publication est une réalisation du portfolio (`PortfolioItem`) publique ;
ce module ajoute les « j'aime » et les enregistrements des visiteurs connectés.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel, UUIDPrimaryKeyModel


class PostLike(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="post_likes")
    item = models.ForeignKey("portfolios.PortfolioItem", on_delete=models.CASCADE, related_name="likes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "j'aime"
        verbose_name_plural = "j'aime"
        constraints = [models.UniqueConstraint(fields=["user", "item"], name="feed_one_like_per_user_and_post")]

    def __str__(self) -> str:
        return f"{self.user_id} aime {self.item_id}"


class PostSave(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="post_saves")
    item = models.ForeignKey("portfolios.PortfolioItem", on_delete=models.CASCADE, related_name="saves")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "publication enregistrée"
        verbose_name_plural = "publications enregistrées"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "item"], name="feed_one_save_per_user_and_post")]

    def __str__(self) -> str:
        return f"{self.user_id} enregistre {self.item_id}"


class PostComment(UUIDPrimaryKeyModel, TimeStampedModel):
    item = models.ForeignKey("portfolios.PortfolioItem", on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="post_comments")
    body = models.CharField("commentaire", max_length=500)
    is_hidden = models.BooleanField("masqué par la modération", default=False)

    class Meta:
        verbose_name = "commentaire"
        verbose_name_plural = "commentaires"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["item", "-created_at"])]

    def __str__(self) -> str:
        return self.body[:60]


class Follow(models.Model):
    """Abonnement d'un membre à un artisan."""

    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="follows")
    profile = models.ForeignKey("profiles.ProfessionalProfile", on_delete=models.CASCADE, related_name="followers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "abonnement à un artisan"
        verbose_name_plural = "abonnements aux artisans"
        constraints = [models.UniqueConstraint(fields=["follower", "profile"], name="feed_one_follow_per_pair")]

    def __str__(self) -> str:
        return f"{self.follower_id} suit {self.profile_id}"
