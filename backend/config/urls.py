from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter
from accounts.views import AuthView, RegistrationView, BotStatusView, BotProfileView, BotResultsView, ProfileView, AdminUsersViewSet, DashboardView
from learning.views import SectionViewSet, TopicViewSet
from assessment.views import TestViewSet, TopicTestViewSet, AttemptViewSet, MyResultsViewSet, AllResultsViewSet, QuestionTransferView

router = DefaultRouter()
router.register("sections", SectionViewSet)
router.register("topics", TopicViewSet, basename="topics")
router.register("tests", TestViewSet, basename="tests")
router.register("topic-tests", TopicTestViewSet, basename="topic-tests")
router.register("attempts", AttemptViewSet, basename="attempts")
router.register("admin/users", AdminUsersViewSet, basename="admin-users")
router.register("results", MyResultsViewSet, basename="results")
router.register("admin/results", AllResultsViewSet, basename="admin-results")
urlpatterns = [path("", TemplateView.as_view(template_name="index.html")), path("django-admin/", admin.site.urls), path("api/auth/telegram/", AuthView.as_view()), path("api/register/", RegistrationView.as_view()), path("api/bot/status/", BotStatusView.as_view()), path("api/bot/profile/", BotProfileView.as_view()), path("api/bot/results/", BotResultsView.as_view()), path("api/profile/", ProfileView.as_view()), path("api/admin/dashboard/", DashboardView.as_view()), path("api/admin/questions/transfer/", QuestionTransferView.as_view()), path("api/", include(router.urls)), path("api/schema/", SpectacularAPIView.as_view(), name="schema"), path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui")]
if settings.DEBUG: urlpatterns += static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)
