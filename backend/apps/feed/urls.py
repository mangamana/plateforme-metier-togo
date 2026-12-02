from django.urls import path

from . import views

app_name = "feed"

urlpatterns = [
    path("feed/", views.FeedView.as_view(), name="feed"),
    path("feed/posts/", views.PostCreateView.as_view(), name="post-create"),
    path("feed/mine/", views.MyPostsView.as_view(), name="mine"),
    path("feed/saved/", views.SavedPostsView.as_view(), name="saved"),
    path("feed/posts/<uuid:pk>/", views.PostDetailView.as_view(), name="post"),
    path("feed/posts/<uuid:pk>/delete/", views.PostDeleteView.as_view(), name="post-delete"),
    path("feed/posts/<uuid:pk>/like/", views.PostToggleView.as_view(kind="like"), name="like"),
    path("feed/posts/<uuid:pk>/save/", views.PostToggleView.as_view(kind="save"), name="save"),
    path("feed/posts/<uuid:pk>/contact/", views.PostContactView.as_view(), name="contact"),
    path("feed/posts/<uuid:pk>/comments/", views.CommentListCreateView.as_view(), name="comments"),
    path("feed/comments/<uuid:pk>/", views.CommentDeleteView.as_view(), name="comment"),
    path("feed/artists/<slug:slug>/", views.ArtistView.as_view(), name="artist"),
    path("feed/artists/<slug:slug>/follow/", views.FollowView.as_view(), name="follow"),
]
