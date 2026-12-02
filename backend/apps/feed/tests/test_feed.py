"""Fil de réalisations : publication, visibilité, « j'aime », enregistrements, contact, modération."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from rest_framework.test import APIClient

from apps.core import files
from apps.core.media import serve_media
from apps.portfolios.models import PortfolioItem
from conftest import login, make_image_bytes

pytestmark = pytest.mark.django_db

FEED = "/api/v1/feed/"
POSTS = "/api/v1/feed/posts/"


def mp4_bytes(seconds: int = 10, timescale: int = 1000, version: int = 0) -> bytes:
    """Petit fichier MP4 minimal : signature « ftyp » et durée lisible dans « moov/mvhd »."""
    ftyp = b"\x00\x00\x00\x14ftypmp42\x00\x00\x00\x00mp42"
    if version == 1:
        body = (
            bytes([1, 0, 0, 0]) + b"\x00" * 16 + timescale.to_bytes(4, "big") + (seconds * timescale).to_bytes(8, "big")
        )
    else:
        body = (
            bytes([0, 0, 0, 0]) + b"\x00" * 8 + timescale.to_bytes(4, "big") + (seconds * timescale).to_bytes(4, "big")
        )
    body += b"\x00" * 80
    mvhd = (8 + len(body)).to_bytes(4, "big") + b"mvhd" + body
    moov = (8 + len(mvhd)).to_bytes(4, "big") + b"moov" + mvhd
    return ftyp + moov


def photo(name="travail.jpg"):
    return SimpleUploadedFile(name, make_image_bytes("JPEG", size=(800, 600)), content_type="image/jpeg")


def video(seconds=10, name="reel.mp4", **kwargs):
    return SimpleUploadedFile(name, mp4_bytes(seconds, **kwargs), content_type="video/mp4")


def publish(api, files_=None, caption="Robe de mariée en wax, cousue main", **extra):
    data = {"caption": caption, "files": files_ if files_ is not None else [photo()], **extra}
    return api.post(POSTS, data, format="multipart")


@pytest.fixture
def pro(make_pro):
    return make_pro("couturier")


@pytest.fixture
def post_id(pro):
    response = publish(pro)
    assert response.status_code == 201, response.content
    return response.data["id"]


def member(make_user, **kwargs):
    api = APIClient()
    user = make_user(**kwargs)
    login(api, user.phone_number)
    api.user = user
    return api


# --------------------------------------------------------------------------
# Lecture du fil
# --------------------------------------------------------------------------
class TestFeedReading:
    def test_anonymous_visitor_sees_the_feed_without_private_data(self, api_client, pro, post_id):
        page = api_client.get(FEED).data
        assert page["count"] == 1
        row = page["results"][0]
        assert row["id"] == post_id
        assert row["author"]["slug"] == pro.profile.slug
        assert row["media"][0]["media_type"] == "IMAGE"
        assert row["liked"] is False and row["saved"] is False and row["is_mine"] is False
        text = str(row)
        assert "phone" not in text and pro.user.phone_number not in text

    def test_newest_first_and_pagination(self, api_client, pro):
        ids = [publish(pro, caption=f"Réalisation numéro {i}").data["id"] for i in range(12)]
        first = api_client.get(FEED).data
        assert first["count"] == 12 and len(first["results"]) == 10
        assert first["results"][0]["id"] == ids[-1]
        assert len(api_client.get(FEED, {"page": 2}).data["results"]) == 2

    def test_filters_by_profession_author_and_text(self, api_client, make_pro, professions):
        tailor, mason = make_pro("couturier"), make_pro("macon")
        publish(tailor, caption="Robe en pagne")
        publish(mason, caption="Mur en briques")
        assert api_client.get(FEED).data["count"] == 2
        assert api_client.get(FEED, {"profession": professions["macon"].pk}).data["count"] == 1
        assert api_client.get(FEED, {"author": tailor.profile.slug}).data["count"] == 1
        assert api_client.get(FEED, {"q": "briques"}).data["results"][0]["author"]["slug"] == mason.profile.slug

    def test_popular_sort(self, api_client, make_user, pro):
        quiet = publish(pro, caption="Peu aimée").data["id"]
        liked = publish(pro, caption="Très aimée").data["id"]
        publish(pro, caption="Plus récente sans mention")
        for _ in range(2):
            member(make_user).post(f"{FEED}posts/{liked}/like/")
        assert api_client.get(FEED, {"sort": "popular"}).data["results"][0]["id"] == liked
        assert quiet != liked

    def test_hidden_content_is_not_listed(self, api_client, pro, post_id):
        item = PortfolioItem.objects.get(pk=post_id)
        item.visibility_status = "PRIVATE"
        item.save()
        assert api_client.get(FEED).data["count"] == 0
        assert api_client.get(f"{POSTS}{post_id}/").status_code == 404

    def test_unpublished_profile_and_empty_post_are_not_listed(self, api_client, pro, post_id):
        PortfolioItem.objects.create(profile=pro.profile, title="Sans média", description="Rien à voir")
        assert api_client.get(FEED).data["count"] == 1
        pro.profile.visibility_status = "DRAFT"
        pro.profile.save()
        assert api_client.get(FEED).data["count"] == 0


# --------------------------------------------------------------------------
# Publier
# --------------------------------------------------------------------------
class TestPublishing:
    def test_publish_photos(self, pro, api_client):
        response = publish(pro, [photo("a.jpg"), photo("b.jpg")], location_text="Lomé, Bè")
        assert response.status_code == 201, response.content
        assert [m["media_type"] for m in response.data["media"]] == ["IMAGE", "IMAGE"]
        assert response.data["is_mine"] is True and response.data["location_label"] == "Lomé, Bè"
        assert api_client.get(FEED).data["count"] == 1

    def test_publish_video_within_the_limit(self, pro):
        response = publish(pro, [video(45)])
        assert response.status_code == 201, response.content
        assert response.data["media"][0]["media_type"] == "VIDEO"
        assert response.data["media"][0]["url"].endswith(".mp4")

    def test_video_over_one_minute_is_refused(self, pro):
        response = publish(pro, [video(61)])
        assert response.status_code == 400 and "trop longue" in str(response.data)
        assert PortfolioItem.objects.count() == 0

    def test_duration_is_read_for_version_1_headers(self):
        assert files.mp4_duration_seconds(io.BytesIO(mp4_bytes(30, version=1))) == 30

    def test_unreadable_or_fake_video_is_refused(self, pro):
        fragment = b"\x00\x00\x00\x14ftypmp42\x00\x00\x00\x00mp42" + b"\x00" * 200  # aucune durée lisible
        response = publish(pro, [SimpleUploadedFile("x.mp4", fragment, content_type="video/mp4")])
        assert response.status_code == 400 and "illisible" in str(response.data)
        fake = SimpleUploadedFile("y.mp4", b"<?php echo 1; ?>" + b"\x00" * 50, content_type="video/mp4")
        assert publish(pro, [fake]).status_code == 400

    def test_video_and_photos_cannot_be_mixed(self, pro):
        assert publish(pro, [video(), photo()]).status_code == 400

    def test_too_many_photos_and_no_file(self, pro):
        assert publish(pro, [photo(f"{i}.jpg") for i in range(7)]).status_code == 400
        assert publish(pro, []).status_code == 400

    def test_caption_is_required(self, pro):
        assert publish(pro, caption="  ").status_code == 400

    def test_a_refused_file_leaves_nothing_behind(self, pro):
        bad = SimpleUploadedFile("faux.jpg", b"pas une image du tout", content_type="image/jpeg")
        assert publish(pro, [photo(), bad]).status_code == 400
        assert PortfolioItem.objects.count() == 0

    def test_only_a_published_professional_can_post(self, make_pro, client_api):
        draft = make_pro("couturier", publish=False)
        response = publish(draft)
        assert response.status_code == 403 and response.data["code"] == "profile_not_published"
        assert publish(client_api).status_code == 403
        assert APIClient().post(POSTS, {"caption": "abc", "files": [photo()]}, format="multipart").status_code == 401

    def test_delete_only_my_own_post(self, pro, make_pro, post_id):
        stranger = make_pro("macon")
        assert stranger.post(f"{POSTS}{post_id}/delete/").status_code in (404, 405)
        assert stranger.delete(f"{POSTS}{post_id}/delete/").status_code == 404
        assert pro.delete(f"{POSTS}{post_id}/delete/").status_code == 204
        assert PortfolioItem.objects.count() == 0

    def test_my_posts_include_hidden_ones(self, pro, post_id):
        PortfolioItem.objects.filter(pk=post_id).update(suspended_by_admin=True, status_note="Test")
        mine = pro.get(f"{FEED}mine/").data["results"]
        assert mine[0]["status"] == "SUSPENDED"


# --------------------------------------------------------------------------
# J'aime, enregistrer, contacter
# --------------------------------------------------------------------------
class TestInteractions:
    def test_like_is_idempotent_and_counted(self, client_api, api_client, post_id):
        assert api_client.post(f"{POSTS}{post_id}/like/").status_code == 401
        for _ in range(2):
            response = client_api.post(f"{POSTS}{post_id}/like/")
            assert response.status_code == 200 and response.data["likes_count"] == 1 and response.data["liked"] is True
        assert api_client.get(f"{POSTS}{post_id}/").data["likes_count"] == 1
        assert api_client.get(f"{POSTS}{post_id}/").data["liked"] is False
        removed = client_api.delete(f"{POSTS}{post_id}/like/")
        assert removed.data["likes_count"] == 0 and removed.data["liked"] is False
        assert client_api.delete(f"{POSTS}{post_id}/like/").status_code == 200

    def test_two_people_like_the_same_post(self, make_user, post_id):
        for _ in range(2):
            response = member(make_user).post(f"{POSTS}{post_id}/like/")
        assert response.data["likes_count"] == 2

    def test_save_and_list_saved(self, client_api, post_id):
        assert client_api.get(f"{FEED}saved/").data["count"] == 0
        assert client_api.post(f"{POSTS}{post_id}/save/").data["saved"] is True
        saved = client_api.get(f"{FEED}saved/").data
        assert saved["count"] == 1 and saved["results"][0]["id"] == post_id
        client_api.delete(f"{POSTS}{post_id}/save/")
        assert client_api.get(f"{FEED}saved/").data["count"] == 0

    def test_cannot_react_to_a_hidden_post(self, client_api, post_id):
        PortfolioItem.objects.filter(pk=post_id).update(suspended_by_admin=True)
        assert client_api.post(f"{POSTS}{post_id}/like/").status_code == 404
        assert client_api.post(f"{POSTS}{post_id}/contact/").status_code == 404

    def test_contact_opens_one_conversation(self, client_api, pro, post_id):
        first = client_api.post(f"{POSTS}{post_id}/contact/")
        assert first.status_code == 201
        again = client_api.post(f"{POSTS}{post_id}/contact/")
        assert again.status_code == 200 and again.data["conversation"] == first.data["conversation"]
        listing = client_api.get("/api/v1/conversations/").data
        rows = listing["results"] if isinstance(listing, dict) else listing
        assert rows[0]["request"]["kind"] == "post" and rows[0]["request"]["is_mine"] is False
        assert pro.get("/api/v1/conversations/").status_code == 200

    def test_cannot_contact_yourself(self, pro, post_id):
        response = pro.post(f"{POSTS}{post_id}/contact/")
        assert response.status_code == 403 and response.data["code"] == "own_post"


# --------------------------------------------------------------------------
# Modération et signalements
# --------------------------------------------------------------------------
class TestModeration:
    def test_report_a_post(self, client_api, pro, post_id):
        payload = {"target_type": "portfolio_item", "target_id": post_id, "category": "INAPPROPRIATE"}
        assert client_api.post("/api/v1/reports/", payload, format="json").status_code == 201
        assert client_api.post("/api/v1/reports/", payload, format="json").status_code == 409
        assert pro.post("/api/v1/reports/", payload, format="json").status_code == 400

    def test_admin_can_hide_and_restore(self, admin_client, client_api, api_client, pro, post_id):
        assert client_api.get("/api/v1/admin/posts/").status_code == 403
        rows = admin_client.get("/api/v1/admin/posts/").data["results"]
        assert rows[0]["id"] == post_id and rows[0]["status"] == "PUBLISHED"
        assert rows[0]["detail_path"] == f"/publications/{post_id}"

        no_reason = admin_client.post(f"/api/v1/admin/posts/{post_id}/suspend/", {}, format="json")
        assert no_reason.status_code == 400
        done = admin_client.post(
            f"/api/v1/admin/posts/{post_id}/suspend/", {"reason": "Contenu choquant"}, format="json"
        )
        assert done.status_code == 200 and done.data["status"] == "SUSPENDED"
        assert api_client.get(FEED).data["count"] == 0
        assert api_client.get(f"/api/v1/professionals/{pro.profile.slug}/").status_code in (200, 404)
        assert pro.get(f"{FEED}mine/").data["results"][0]["status"] == "SUSPENDED"

        back = admin_client.post(f"/api/v1/admin/posts/{post_id}/restore/", {}, format="json")
        assert back.status_code == 200 and back.data["status"] == "PUBLISHED"
        assert api_client.get(FEED).data["count"] == 1


# --------------------------------------------------------------------------
# Lecture des vidéos
# --------------------------------------------------------------------------
class TestMediaRange:
    @pytest.fixture
    def sample(self, tmp_path):
        (tmp_path / "clip.mp4").write_bytes(bytes(range(100)))
        return tmp_path

    def get(self, sample, header=None):
        extra = {"HTTP_RANGE": header} if header else {}
        return serve_media(RequestFactory().get("/media/clip.mp4", **extra), "clip.mp4", document_root=str(sample))

    def test_full_file_announces_range_support(self, sample):
        response = self.get(sample)
        assert response.status_code == 200 and response["Accept-Ranges"] == "bytes"

    def test_partial_content(self, sample):
        response = self.get(sample, "bytes=10-19")
        assert response.status_code == 206 and response["Content-Range"] == "bytes 10-19/100"
        assert response.content == bytes(range(10, 20))

    def test_open_ended_and_suffix_ranges(self, sample):
        assert self.get(sample, "bytes=90-").content == bytes(range(90, 100))
        assert self.get(sample, "bytes=-5").content == bytes(range(95, 100))

    def test_unsatisfiable_range_and_path_escape(self, sample):
        assert self.get(sample, "bytes=500-600").status_code == 416
        from django.http import Http404

        with pytest.raises(Http404):
            serve_media(RequestFactory().get("/media/x"), "../secret", document_root=str(sample))


# --------------------------------------------------------------------------
# Commentaires, abonnements, profil d'artisan
# --------------------------------------------------------------------------
class TestComments:
    def test_comment_list_and_count(self, client_api, api_client, post_id):
        url = f"{POSTS}{post_id}/comments/"
        assert api_client.post(url, {"body": "Beau"}, format="json").status_code == 401
        assert client_api.post(url, {"body": "   "}, format="json").status_code == 400
        assert client_api.post(url, {"body": "x" * 501}, format="json").status_code == 400
        created = client_api.post(url, {"body": "Très beau travail"}, format="json")
        assert created.status_code == 201 and created.data["can_delete"] is True
        rows = api_client.get(url).data["results"]
        assert rows[0]["body"] == "Très beau travail" and rows[0]["author_name"] == "Kofi A."
        assert client_api.user.phone_number not in str(rows)
        assert api_client.get(f"{POSTS}{post_id}/").data["comments_count"] == 1

    def test_only_author_or_artist_can_delete(self, client_api, pro, make_user, post_id):
        url = f"{POSTS}{post_id}/comments/"
        first = client_api.post(url, {"body": "Un"}, format="json").data["id"]
        second = client_api.post(url, {"body": "Deux"}, format="json").data["id"]
        assert member(make_user).delete(f"{FEED}comments/{first}/").status_code == 404
        assert client_api.delete(f"{FEED}comments/{first}/").status_code == 204
        assert pro.delete(f"{FEED}comments/{second}/").status_code == 204

    def test_report_and_hide_a_comment(self, client_api, pro, admin_client, api_client, post_id):
        url = f"{POSTS}{post_id}/comments/"
        comment = client_api.post(url, {"body": "Insulte"}, format="json").data["id"]
        payload = {"target_type": "post_comment", "target_id": comment, "category": "ABUSE"}
        assert client_api.post("/api/v1/reports/", payload, format="json").status_code == 400
        assert pro.post("/api/v1/reports/", payload, format="json").status_code == 201
        from apps.administration import moderation

        moderation.run_action("post_comment", comment, "hide", admin_client.user, "Insulte")
        assert api_client.get(url).data["count"] == 0
        assert api_client.get(f"{POSTS}{post_id}/").data["comments_count"] == 0

    def test_counters_do_not_multiply(self, client_api, make_user, post_id):
        client_api.post(f"{POSTS}{post_id}/like/")
        member(make_user).post(f"{POSTS}{post_id}/like/")
        client_api.post(f"{POSTS}{post_id}/save/")
        for text in ("a", "b", "c"):
            client_api.post(f"{POSTS}{post_id}/comments/", {"body": text}, format="json")
        row = client_api.get(f"{POSTS}{post_id}/").data
        assert (row["likes_count"], row["saves_count"], row["comments_count"]) == (2, 1, 3)


class TestArtists:
    def test_follow_and_following_feed(self, client_api, api_client, make_pro, pro, post_id):
        publish(make_pro("macon"), caption="Un mur")
        url = f"{FEED}artists/{pro.profile.slug}/"
        assert api_client.post(f"{url}follow/").status_code == 401
        assert api_client.get(FEED, {"following": "1"}).data["count"] == 0
        for _ in range(2):
            followed = client_api.post(f"{url}follow/")
        assert followed.data["followers"] == 1 and followed.data["is_followed"] is True
        mine = client_api.get(FEED, {"following": "1"}).data
        assert mine["count"] == 1 and mine["results"][0]["author"]["followed"] is True
        assert client_api.delete(f"{url}follow/").data["followers"] == 0
        assert pro.post(f"{url}follow/").status_code == 400

    def test_artist_header_shows_whatsapp_only_when_chosen(self, api_client, client_api, pro, post_id):
        client_api.post(f"{POSTS}{post_id}/like/")
        url = f"{FEED}artists/{pro.profile.slug}/"
        data = api_client.get(url).data
        assert data["whatsapp"] == "" and data["likes"] == 1 and data["posts_count"] == 1
        assert pro.user.phone_number not in str(data)
        saved = pro.patch("/api/v1/profiles/me/", {"whatsapp_number": "90 11 22 33"}, format="json")
        assert saved.status_code == 200 and saved.data["whatsapp_number"] == "+22890112233"
        assert api_client.get(url).data["whatsapp"] == "+22890112233"
        assert pro.patch("/api/v1/profiles/me/", {"whatsapp_number": "abc"}, format="json").status_code == 400
        assert pro.get(url).data["is_me"] is True

    def test_unpublished_artist_is_not_found(self, api_client, make_pro):
        draft = make_pro("couturier", publish=False)
        assert api_client.get(f"{FEED}artists/{draft.profile.slug}/").status_code == 404

    def test_type_filter_and_search_by_name(self, api_client, pro, post_id):
        publish(pro, [video()], caption="Mon atelier")
        assert api_client.get(FEED, {"type": "video"}).data["count"] == 1
        assert api_client.get(FEED, {"type": "photo"}).data["count"] == 1
        assert api_client.get(FEED, {"q": pro.user.first_name}).data["count"] == 2
