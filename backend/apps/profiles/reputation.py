"""Réputation d'un professionnel : moyenne des avis publiés et prestations terminées."""

from django.db.models import Avg, Count


def reputation(profile) -> dict:
    stats = profile.reviews.filter(status="PUBLISHED").aggregate(
        average=Avg("rating_overall"),
        count=Count("id"),
        quality=Avg("rating_quality"),
        timeliness=Avg("rating_timeliness"),
        communication=Avg("rating_communication"),
        professionalism=Avg("rating_professionalism"),
    )
    count = stats["count"] or 0

    def rounded(value):
        return round(float(value), 2) if value is not None else None

    return {
        "average": rounded(stats["average"]),
        "count": count,
        "criteria": {
            "quality": rounded(stats["quality"]),
            "timeliness": rounded(stats["timeliness"]),
            "communication": rounded(stats["communication"]),
            "professionalism": rounded(stats["professionalism"]),
        },
        "completed_jobs": profile.jobs.filter(status="COMPLETED").count(),
    }
