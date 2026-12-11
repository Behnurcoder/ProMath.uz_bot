import math, json
import csv
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from django.db.models import Q
from rest_framework.response import Response
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from audit.models import AdminActivityLog
from accounts.permissions import AdminPermission
from learning.models import Section, Topic
from .models import AnswerOption, Question, TestAttempt, TestAnswer, TestResult
from .serializers import AdminResultSerializer, ResultSerializer
from learning.models import Topic
import random

def public_question(q):
    return {"id":q.id,"kind":q.kind,"stem":q.stem,"payload":q.payload}

class TestViewSet(viewsets.ViewSet):
    def list(self,request):
        return Response([{"id":s.id,"code":s.code,"name":s.name,"duration_minutes":s.duration_minutes,"question_count":s.question_count,"variants":s.variants.count()} for s in Section.objects.all()])
    @action(detail=True,methods=["get"])
    def variants(self,request,pk=None):
        section=Section.objects.get(pk=pk)
        return Response([{"id":v.id,"number":v.number,"questions":v.items.filter(is_addon=False).count(),"addon_questions":v.items.filter(is_addon=True).count()} for v in section.variants.all()])
    @action(detail=True,methods=["post"])
    def start(self,request,pk=None):
        section=Section.objects.get(pk=pk); variant_id=request.data.get("variant")
        variant=section.variants.filter(pk=variant_id).first() if variant_id else None
        include_ped=bool(request.data.get("include_pedagogy",False))
        if variant:
            rows=variant.items.select_related("question").filter(is_addon=False).order_by("position")
            if include_ped: rows=variant.items.select_related("question").order_by("position")
            questions=[r.question for r in rows]
        else:
            questions=build_random_exam(section,include_ped)
        if not questions: raise ValidationError("Savollar bazada topilmadi. Legacy importini bajaring.")
        minutes=section.duration_minutes+(30 if section.code=="at" and include_ped else 0)
        deadline=timezone.now()+timedelta(minutes=minutes)
        with transaction.atomic():
            attempt=TestAttempt.objects.create(user=request.user,section=section,variant=variant,title=f"{section.name}"+(f" · {variant.number}-variant" if variant else " · umumiy test"),deadline=deadline,max_score=len(questions))
            TestAnswer.objects.bulk_create([TestAnswer(attempt=attempt,question=q,position=i) for i,q in enumerate(questions,1)])
            transaction.on_commit(lambda: schedule_expiry(attempt.pk,deadline))
        return Response({"attempt_id":attempt.id,"title":attempt.title,"duration_seconds":minutes*60,"deadline":deadline,"questions":[{"position":i,"question":public_question(q)} for i,q in enumerate(questions,1)]},status=201)

def build_random_exam(section,include_ped=False):
    base=Question.objects.filter(sections=section).distinct()
    def choose(qs,n):
        rows=list(qs.order_by("?")[:n])
        if len(rows)<n: raise ValidationError(f"Imtihon blokini yig‘ish uchun savollar yetarli emas ({n} kerak, {len(rows)} topildi).")
        return rows
    if section.code=="ms":
        closed=base.filter(kind=Question.Kind.CHOICE).exclude(payload__has_key="match_item").exclude(topic__source_id__gte=39)
        match=base.filter(kind=Question.Kind.CHOICE,payload__has_key="match_item")
        opened=base.filter(kind=Question.Kind.OPEN).exclude(topic__source_id__gte=39)
        return choose(closed,32)+choose(match,3)+choose(opened,10)
    specialty=base.filter(kind=Question.Kind.CHOICE).exclude(topic__source_id__in=[39,40,41]).exclude(payload__has_key="match_item")
    norms=base.filter(topic__source_id=40)
    pedagogy=base.filter(topic__source_id=41)
    core=choose(specialty,35)+choose(norms,5)
    return core+choose(pedagogy,10) if include_ped else core

class TopicTestViewSet(viewsets.ViewSet):
    @action(detail=True,methods=["post"])
    def start(self,request,pk=None):
        topic=Topic.objects.filter(source_id=pk).first()
        if not topic: raise NotFound("Mavzu topilmadi.")
        qs=list(Question.objects.filter(topic=topic,sections__code__in=["ms","at"]).distinct())
        if not qs: raise ValidationError("Bu mavzu bo‘yicha generator savollari topilmadi.")
        questions=random.sample(qs,min(10,len(qs))); deadline=timezone.now()+timedelta(minutes=20)
        attempt=TestAttempt.objects.create(user=request.user,topic=topic,title=f"Mavzu testi · {topic.name}",deadline=deadline,max_score=len(questions))
        TestAnswer.objects.bulk_create([TestAnswer(attempt=attempt,question=q,position=i) for i,q in enumerate(questions,1)])
        schedule_expiry(attempt.pk,deadline)
        return Response({"attempt_id":attempt.id,"title":attempt.title,"duration_seconds":1200,"deadline":deadline,"questions":[{"position":i,"question":public_question(q)} for i,q in enumerate(questions,1)]},status=201)

def schedule_expiry(attempt_id,deadline):
    try:
        from .tasks import expire_test_attempt
        expire_test_attempt.apply_async(args=[attempt_id],eta=deadline)
    except Exception: pass

class AttemptViewSet(viewsets.ViewSet):
    @action(detail=False,methods=["get"])
    def history(self,request): return Response(ResultSerializer(TestResult.objects.filter(user=request.user).order_by("-created_at"),many=True).data)
    @action(detail=True,methods=["post"])
    def answers(self,request,pk=None):
        attempt=TestAttempt.objects.filter(pk=pk,user=request.user,state="active").first()
        if not attempt: raise NotFound("Faol test topilmadi.")
        if timezone.now()>=attempt.deadline: return finish_attempt(attempt,True)
        row=attempt.answers.filter(position=request.data.get("position")).first()
        if not row: raise ValidationError("Savol o‘rni noto‘g‘ri.")
        response=request.data.get("response")
        if not isinstance(response,dict): raise ValidationError("Javob formati noto‘g‘ri.")
        if row.question.kind==Question.Kind.OPEN:
            parts=response.get("parts")
            expected=len(row.question.answer_data.get("parts",[]))
            if not isinstance(parts,list) or len(parts)>expected or any(not isinstance(x,(str,int,float)) or len(str(x))>128 for x in parts): raise ValidationError("Ochiq savol javoblari noto‘g‘ri.")
        else:
            try: choice=int(response.get("choice",-1))
            except (ValueError,TypeError): choice=-1
            options=row.question.payload.get("options",[])
            if not 0<=choice<len(options): raise ValidationError("Javob varianti noto‘g‘ri.")
            response={"choice":choice}
        row.response=response; row.save(update_fields=["response"])
        return Response({"saved":True})
    @action(detail=True,methods=["post"])
    def finish(self,request,pk=None):
        attempt=TestAttempt.objects.filter(pk=pk,user=request.user).first()
        if not attempt: raise NotFound("Faol test topilmadi.")
        if attempt.state!="active": return Response(ResultSerializer(attempt.result).data)
        return finish_attempt(attempt,timezone.now()>=attempt.deadline)

def parse_number(value):
    try:
        s=str(value).strip().replace("−","-").replace(",",".").replace(" ","")
        if "/" in s:
            a,b=s.split("/",1); return float(a)/float(b)
        return float(s)
    except (ValueError,TypeError,ZeroDivisionError): return None

def is_same(a,b):
    x,y=parse_number(a),parse_number(b)
    if x is not None and y is not None: return math.isclose(x,y,rel_tol=1e-6,abs_tol=1e-8)
    return str(a or "").strip().casefold()==str(b or "").strip().casefold()

def grade(row):
    ans=row.question.answer_data; response=row.response
    if not response or (row.question.kind==Question.Kind.OPEN and not any(str(v).strip() for v in response.get("parts",[]))): return 0,False,True
    if row.question.kind==Question.Kind.OPEN:
        submitted=response.get("parts",[]) if isinstance(response,dict) else []; expected=ans.get("parts",[])
        points=sum(is_same(value,expected[i]) for i,value in enumerate(submitted) if i<len(expected))
        return points,points==len(expected),False
    correct=isinstance(response,dict) and str(response.get("choice"))==str(ans.get("choice"))
    return int(correct),bool(correct),False

@transaction.atomic
def finish_attempt(attempt,expired=False):
    attempt=TestAttempt.objects.select_for_update().get(pk=attempt.pk)
    if attempt.state!="active": return Response(ResultSerializer(attempt.result).data)
    correct=wrong=unanswered=score=0
    answers=list(attempt.answers.select_related("question"))
    for row in answers:
        points,is_correct,is_empty=grade(row); score+=points; row.score=points; row.is_correct=is_correct
        if is_empty: unanswered+=1
        elif is_correct: correct+=1
        else: wrong+=1
        row.save(update_fields=["score","is_correct"])
    now=timezone.now(); attempt.state=TestAttempt.State.EXPIRED if expired else TestAttempt.State.FINISHED; attempt.finished_at=now
    attempt.duration_seconds=max(0,int((now-attempt.started_at).total_seconds()))
    raw_max=sum(max(1,len(a.question.answer_data.get("parts",[]))) if a.question.kind==Question.Kind.OPEN else 1 for a in answers)
    if attempt.section_id and attempt.section.code=="ms": score=round(score/raw_max*75,1) if raw_max else 0; max_score=75
    elif attempt.section_id and attempt.section.code=="at": score=score*2; max_score=raw_max*2
    else: max_score=raw_max
    attempt.score=score; attempt.max_score=max_score
    attempt.correct_count=correct; attempt.wrong_count=wrong; attempt.unanswered_count=unanswered; attempt.save()
    percent=round((score/max_score*100),2) if max_score else 0
    result=TestResult.objects.create(attempt=attempt,user=attempt.user,title=attempt.title,correct=correct,wrong=wrong,unanswered=unanswered,percent=percent,score=score,max_score=max_score,duration_seconds=attempt.duration_seconds)
    return Response(ResultSerializer(result).data)

class MyResultsViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=ResultSerializer
    def get_queryset(self): return TestResult.objects.filter(user=self.request.user).order_by("-created_at")

class AllResultsViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes=[AdminPermission]; required_admin_permission="results_view"; serializer_class=AdminResultSerializer
    def get_permissions(self):
        self.required_admin_permission="reports_export" if self.action=="export_csv" else "results_view"
        return super().get_permissions()
    def get_queryset(self): return TestResult.objects.select_related("user").all().order_by("-created_at")
    @action(detail=False,methods=["get"])
    def export_csv(self,request):
        out=HttpResponse(content_type="text/csv; charset=utf-8"); out["Content-Disposition"]='attachment; filename="promath-results.csv"'; out.write("\ufeff")
        writer=csv.writer(out); writer.writerow(["Ism","Familiya","Telegram ID","Test","To‘g‘ri","Noto‘g‘ri","Javobsiz","Foiz","Ball","Sana"])
        for r in self.get_queryset(): writer.writerow([r.user.first_name,r.user.last_name,r.user.telegram_id,r.title,r.correct,r.wrong,r.unanswered,r.percent,r.score,r.created_at.isoformat()])
        AdminActivityLog.objects.create(actor=request.user,action="results_export_csv",object_type="TestResult",details={"count":self.get_queryset().count()})
        return out

class QuestionTransferView(APIView):
    permission_classes=[AdminPermission]
    required_admin_permission="questions_manage"
    def get(self,request):
        rows=Question.objects.select_related("topic").prefetch_related("sections","answer_options").all()
        return Response([{"source_key":q.source_key,"source_id":q.source_id,"topic_source_id":q.topic.source_id if q.topic else None,"section_codes":[s.code for s in q.sections.all()],"kind":q.kind,"stem":q.stem,"payload":q.payload,"answer_data":q.answer_data,"explanation":q.explanation,"options":[{"position":o.position,"body":o.body,"is_correct":o.is_correct} for o in q.answer_options.all()]} for q in rows])
    @transaction.atomic
    def post(self,request):
        rows=request.data if isinstance(request.data,list) else request.data.get("questions")
        if not isinstance(rows,list) or len(rows)>10000: raise ValidationError("Savollar JSON ro‘yxati bo‘lishi va 10 000 tadan oshmasligi kerak.")
        sections={s.code:s for s in Section.objects.all()}; imported=[]
        for i,d in enumerate(rows,1):
            if not isinstance(d,dict) or not d.get("stem") or d.get("kind") not in ("choice","open","match"):
                raise ValidationError({"index":i,"detail":"Savol turi yoki matni noto‘g‘ri."})
            answer=d.get("answer_data",{}); payload=d.get("payload",{}); options=d.get("options",[])
            if d["kind"] in ("choice","match"):
                try: correct_index=int(answer.get("choice",-1))
                except (ValueError,TypeError): correct_index=-1
                marked=[n for n,o in enumerate(options) if isinstance(o,dict) and o.get("is_correct")]
                if not options or not 0<=correct_index<len(options) or marked!=[correct_index]:
                    raise ValidationError({"index":i,"detail":"Tanlov savolida answer_data.choice va options.is_correct mos kelishi kerak."})
            key=d.get("source_key") or __import__("hashlib").sha256(json.dumps(d,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            topic=Topic.objects.filter(source_id=d.get("topic_source_id")).first() if d.get("topic_source_id") else None
            q,_=Question.objects.update_or_create(source_key=key,defaults={"topic":topic,"source_id":d.get("source_id",""),"kind":d["kind"],"stem":d["stem"],"payload":payload,"answer_data":answer,"explanation":d.get("explanation","")})
            codes=d.get("section_codes",[]); q.sections.set([sections[x] for x in codes if x in sections])
            q.answer_options.all().delete()
            AnswerOption.objects.bulk_create([AnswerOption(question=q,position=int(o.get("position",n)),body=o.get("body",""),is_correct=bool(o.get("is_correct",False))) for n,o in enumerate(options,1)])
            imported.append(q.pk)
        AdminActivityLog.objects.create(actor=request.user,action="questions_import",object_type="Question",details={"count":len(imported)})
        return Response({"imported":len(imported),"ids":imported},status=status.HTTP_201_CREATED)
