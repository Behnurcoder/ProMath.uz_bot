import json, os
from django.conf import settings
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.models import User
from accounts.models import AdminPermission as Grant
from accounts.permissions import AdminPermission
from accounts.telegram import verify_init_data
from assessment.models import TestResult
from assessment.models import Notification
from learning.models import Topic
from audit.models import AdminActivityLog

class AuthView(APIView):
    permission_classes=[AllowAny]; authentication_classes=[]
    def post(self,request):
        data=verify_init_data(request.data.get("init_data", ""))
        if not data: return Response({"detail":"Telegram sessiyasi tekshiruvdan o‘tmadi."},status=401)
        tg=json.loads(data["user"]); user=User.objects.filter(telegram_id=tg["id"]).first()
        if not user: return Response({"detail":"Avval bot orqali ro‘yxatdan o‘ting."},status=403)
        if user.status != User.Status.APPROVED: return Response({"detail":"Arizangiz tasdiqlanmagan yoki hisob faol emas.","status":user.status},status=403)
        return Response({"ok":True,"user":{"id":user.id,"first_name":user.first_name,"last_name":user.last_name,"kind":user.kind,"is_admin":user.is_admin,"is_superadmin":user.is_superuser,"photo_url":tg.get("photo_url","")}})

class RegistrationView(APIView):
    permission_classes=[AllowAny]; authentication_classes=[]
    def post(self,request):
        expected=os.getenv("BOT_API_SECRET","")
        if not expected or request.headers.get("X-Bot-Secret") != expected: return Response({"detail":"Ruxsat yo‘q."},status=403)
        d=request.data
        if not all(d.get(k) for k in ("telegram_id","first_name","phone","kind")) or d.get("kind") not in ("student","teacher"):
            return Response({"detail":"Ism, telefon va foydalanuvchi turi majburiy."},status=400)
        is_root=str(d["telegram_id"]) in settings.SUPERADMIN_TELEGRAM_IDS
        user,created=User.objects.get_or_create(telegram_id=d["telegram_id"],defaults={"username":f"tg_{d['telegram_id']}","first_name":d["first_name"],"last_name":d.get("last_name", ""),"phone":d["phone"],"kind":d["kind"],"telegram_username":d.get("username", ""),"status":User.Status.APPROVED if is_root else User.Status.PENDING,"is_superuser":is_root,"is_staff":is_root})
        if is_root and not created and (not user.is_superuser or user.status!=User.Status.APPROVED):
            user.is_superuser=True; user.is_staff=True; user.status=User.Status.APPROVED; user.save(update_fields=["is_superuser","is_staff","status"])
        return Response({"created":created,"status":user.status},status=201 if created else 200)

class BotStatusView(APIView):
    permission_classes=[AllowAny]; authentication_classes=[]
    def post(self,request):
        expected=os.getenv("BOT_API_SECRET","")
        if not expected or request.headers.get("X-Bot-Secret") != expected: return Response({"detail":"Ruxsat yo‘q."},status=403)
        u=User.objects.filter(telegram_id=request.data.get("telegram_id")).first()
        return Response({"status":u.status if u else "not_found"})

class BotProfileView(APIView):
    permission_classes=[AllowAny]; authentication_classes=[]
    def post(self,request):
        if not settings.BOT_API_SECRET or request.headers.get("X-Bot-Secret")!=settings.BOT_API_SECRET: return Response({"detail":"Ruxsat yo‘q."},status=403)
        u=User.objects.filter(telegram_id=request.data.get("telegram_id")).first()
        if not u: return Response({"detail":"Foydalanuvchi topilmadi."},status=404)
        return Response({"first_name":u.first_name,"last_name":u.last_name,"phone":u.phone,"kind":u.kind,"status":u.status})

class BotResultsView(APIView):
    permission_classes=[AllowAny]; authentication_classes=[]
    def post(self,request):
        if not settings.BOT_API_SECRET or request.headers.get("X-Bot-Secret")!=settings.BOT_API_SECRET: return Response({"detail":"Ruxsat yo‘q."},status=403)
        u=User.objects.filter(telegram_id=request.data.get("telegram_id")).first()
        if not u or u.status!=User.Status.APPROVED: return Response({"detail":"Faol hisob topilmadi."},status=404)
        return Response([{"title":r.title,"percent":r.percent,"date":r.created_at.strftime("%d.%m.%Y %H:%M")} for r in TestResult.objects.filter(user=u).order_by("-created_at")[:5]])

class ProfileView(APIView):
    def get(self,request):
        u=request.user; stats=TestResult.objects.filter(user=u).aggregate(total=Count("id"),avg=Avg("percent"))
        best=TestResult.objects.filter(user=u).order_by("-percent").values_list("percent",flat=True).first()
        perms=set(u.permissions or [])|set(u.admin_grants.select_related("permission").values_list("permission__code",flat=True))
        completed=u.results.filter(attempt__topic__isnull=False,percent__gte=70).values("attempt__topic_id").distinct().count()
        return Response({"id":u.id,"first_name":u.first_name,"last_name":u.last_name,"phone":u.phone,"kind":u.kind,"status":u.status,"is_admin":u.is_admin,"is_superadmin":u.is_superuser,"permissions":sorted(perms),"tests":stats["total"] or 0,"average":round(stats["avg"] or 0,1),"best":best or 0,"topics_completed":completed,"topics_total":Topic.objects.count()})

class AdminUsersViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes=[AdminPermission]; required_admin_permission="users_view"
    def get_queryset(self): return User.objects.all().order_by("-created_at")
    def list(self,request,*args,**kwargs):
        qs=self.get_queryset(); state=request.query_params.get("status"); kind=request.query_params.get("kind"); query=request.query_params.get("q")
        if state: qs=qs.filter(status=state)
        if kind: qs=qs.filter(kind=kind)
        if query:
            filters=Q(first_name__icontains=query)|Q(last_name__icontains=query)|Q(phone__icontains=query)
            if query.isdigit(): filters|=Q(telegram_id=int(query))
            qs=qs.filter(filters)
        return Response([{"id":u.id,"first_name":u.first_name,"last_name":u.last_name,"phone":u.phone,"telegram_id":u.telegram_id,"kind":u.kind,"status":u.status,"created_at":u.created_at} for u in qs[:500]])
    @action(detail=True,methods=["post"])
    def approve(self,request,pk=None): return self._status(request,pk,User.Status.APPROVED)
    @action(detail=True,methods=["post"])
    def reject(self,request,pk=None): return self._status(request,pk,User.Status.REJECTED)
    @action(detail=True,methods=["post"])
    def block(self,request,pk=None): return self._status(request,pk,User.Status.BLOCKED)
    @action(detail=True,methods=["post"])
    def activate(self,request,pk=None): return self._status(request,pk,User.Status.APPROVED)
    def _status(self,request,pk,state):
        if not request.user.is_superuser and not (request.user.is_admin and ("users_approve" in request.user.permissions or Grant.objects.filter(user=request.user,permission__code="users_approve").exists())): return Response({"detail":"Foydalanuvchi holatini boshqarish huquqi berilmagan."},status=403)
        user=self.get_object()
        if user.is_superuser and state!=User.Status.APPROVED: return Response({"detail":"Superadmin hisobini bu amal bilan bloklab yoki rad etib bo‘lmaydi."},status=400)
        old=user.status; user.status=state; user.save(update_fields=["status"])
        AdminActivityLog.objects.create(actor=request.user,action=f"user_{state}",object_type="User",object_id=user.pk,details={"from":old,"to":state})
        text="Hisobingiz tasdiqlandi. Mini App’dan foydalanishingiz mumkin." if state==User.Status.APPROVED else ("Arizangiz rad etildi." if state==User.Status.REJECTED else "Hisobingiz bloklandi.")
        note=Notification.objects.create(user=user,text=text)
        from .tasks import send_status_notification, _send_notification
        try: send_status_notification.delay(note.pk)
        except Exception:
            try: _send_notification(note.pk)
            except Exception: pass
        return Response({"id":user.pk,"status":user.status})

class DashboardView(APIView):
    permission_classes=[AdminPermission]; required_admin_permission="users_view"
    def get(self,request):
        today=timezone.localdate()
        return Response({"users":User.objects.count(),"approved":User.objects.filter(status="approved").count(),"pending":User.objects.filter(status="pending").count(),"blocked":User.objects.filter(status="blocked").count(),"students":User.objects.filter(kind="student").count(),"teachers":User.objects.filter(kind="teacher").count(),"tests":TestResult.objects.count(),"today_tests":TestResult.objects.filter(created_at__date=today).count(),"average":TestResult.objects.aggregate(v=Avg("percent"))["v"] or 0})
