import hashlib, json, subprocess
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from assessment.models import AnswerOption, Question, TestVariant, TestVariantQuestion
from learning.models import Lesson, Section, Topic
from accounts.models import Permission

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def normalize_question(raw):
    kind="open" if raw.get("t")=="op" else "choice"
    payload={"gid":raw.get("gid"),"level":raw.get("lv"),"context":raw.get("ctx",""),"figure":raw.get("fig",""),"parts":[]}
    answer={}
    if kind=="choice":
        opts=raw.get("opts",[]); payload["options"]=[o.get("h","") if isinstance(o,dict) else o for o in opts]
        answer["choice"]=next((i for i,o in enumerate(opts) if isinstance(o,dict) and o.get("ok")),0)
        if "mt" in raw: payload["match_item"]=raw["mt"]
    else:
        parts=raw.get("parts",[]); payload["parts"]=[{"prompt":p.get("q",""),"label":chr(97+i)+")"} for i,p in enumerate(parts)]
        answer["parts"]=[p.get("v") for p in parts]
    return kind,raw.get("q",raw.get("ctx","Savol")),payload,answer,raw.get("e","")

def expand_generator_question(raw):
    if raw.get("t")!="m": return [raw]
    opts=raw.get("opts",[])
    return [{"gid":raw.get("gid"),"t":"s","topic":raw.get("topic"),"lv":raw.get("lv"),"q":item.get("q",""),"opts":[{"h":text,"ok":i==item.get("ci")} for i,text in enumerate(opts)],"ctx":raw.get("ctx",""),"fig":raw.get("fig","") if pos==0 else "","e":raw.get("e",""),"mt":pos} for pos,item in enumerate(raw.get("its",[]))]

class Command(BaseCommand):
    help="Legacy HTMLdagi mavzu, nazariya, generator misollari va qat’iy variantlarni idempotent import qiladi."
    def add_arguments(self,parser):
        root=Path(getattr(settings,"ASSET_ROOT",Path(settings.BASE_DIR).parent))
        parser.add_argument("--source",default=str(root/"legacy"/"Matematika tayorlov.html"))
        parser.add_argument("--json",default="")
    def handle(self,*args,**opts):
        source=Path(opts["source"]); export=Path(opts["json"]) if opts["json"] else source.with_name("export.json")
        if not export.exists() or export.stat().st_mtime < source.stat().st_mtime:
            script=Path(getattr(settings,"ASSET_ROOT",Path(settings.BASE_DIR).parent))/"scripts"/"export_legacy.js"
            try: subprocess.run(["node",str(script),str(source),str(export)],check=True,capture_output=True,text=True)
            except (OSError,subprocess.CalledProcessError) as exc: raise CommandError(f"Legacy eksport muvaffaqiyatsiz: {exc}")
        data=json.loads(export.read_text(encoding="utf-8"))
        self.import_data(data)
    @transaction.atomic
    def import_data(self,data):
        src="Matematika tayorlov.html"
        ms,_=Section.objects.update_or_create(code="ms",defaults={"name":data["sections"]["ms"]["name"],"duration_minutes":150,"question_count":45,"source":src})
        at,_=Section.objects.update_or_create(code="at",defaults={"name":data["sections"]["at"]["name"],"duration_minutes":120,"question_count":40,"source":src})
        topics={}
        for raw in data["topics"]:
            content=data["theory"].get(str(raw["id"]),{})
            obj,_=Topic.objects.update_or_create(source_id=raw["id"],defaults={"name":raw["name"],"block":raw.get("b",0),"content":content,"source_hash":digest(content)})
            topics[raw["id"]]=obj
            for kind,key,rows in ((Lesson.Kind.THEORY,"cards",content.get("cards",[])),(Lesson.Kind.KEY,"keys",content.get("keys",[])),(Lesson.Kind.SOLVED,"solved",content.get("solved",[])),(Lesson.Kind.PRACTICE,"practice",content.get("prac",[]))):
                for position,row in enumerate(rows,1):
                    body=row if isinstance(row,dict) else {"content":row}
                    Lesson.objects.update_or_create(topic=obj,kind=kind,position=position,defaults={"title":body.get("h",body.get("q",""))[:300],"body":body,"source_hash":digest(body)})
            if content.get("memo"):
                Lesson.objects.update_or_create(topic=obj,kind=Lesson.Kind.NOTE,position=1,defaults={"title":"Eslatma","body":{"html":content["memo"]},"source_hash":digest(content["memo"])})
        for code,name in [("users_view","Foydalanuvchilarni ko‘rish"),("users_approve","Foydalanuvchilar holatini boshqarish"),("topics_manage","Mavzularni boshqarish"),("questions_manage","Savollarni boshqarish"),("tests_manage","Test variantlarini boshqarish"),("results_view","Natijalarni ko‘rish"),("reports_export","Hisobotlarni olish")]: Permission.objects.update_or_create(code=code,defaults={"name":name})
        qcache={}
        def upsert(raw,sections):
            kind,stem,payload,answer,explanation=normalize_question(raw)
            body={"kind":kind,"stem":stem,"payload":payload,"answer":answer,"explanation":explanation}
            key=digest(body)
            if key not in qcache:
                obj,_=Question.objects.update_or_create(source_key=key,defaults={"topic":topics.get(raw.get("topic")),"source_id":raw.get("gid",""),"kind":kind,"stem":stem,"payload":payload,"answer_data":answer,"explanation":explanation})
                obj.answer_options.all().delete()
                AnswerOption.objects.bulk_create([AnswerOption(question=obj,position=i+1,body=option.get("h","") if isinstance(option,dict) else str(option),is_correct=bool(option.get("ok")) if isinstance(option,dict) else False) for i,option in enumerate(raw.get("opts",[]))])
                qcache[key]=obj
            q=qcache[key]; q.sections.add(*sections)
            return q
        sections_by_code={"ms":ms,"at":at}
        for gen in data["generators"]:
            tid=gen.get("topic")
            dest=[ms,at] if tid not in (39,40,41) else ([at] if tid in (39,40,41) else [])
            for raw in gen.get("samples",[]):
                for expanded in expand_generator_question(raw): upsert(expanded,dest)
        variant_counts={"ms":[],"at":[]}
        for code in ("ms","at"):
            sec=sections_by_code[code]
            for number,(base,addon) in enumerate(zip(data["certificate"][code],data["certificate"]["atPedagogy"] if code=="at" else [[]]*20),1):
                var,_=TestVariant.objects.update_or_create(section=sec,number=number,defaults={"source_key":f"legacy-{code}-variant-{number}"})
                var.items.all().delete()
                rows=[]
                for position,raw in enumerate(base,1): rows.append(TestVariantQuestion(variant=var,question=upsert(raw,[sec]),position=position,is_addon=False))
                if code=="at":
                    for offset,raw in enumerate(addon,1): rows.append(TestVariantQuestion(variant=var,question=upsert(raw,[sec]),position=40+offset,is_addon=True))
                TestVariantQuestion.objects.bulk_create(rows)
                variant_counts[code].append(len(rows))
        stale=Question.objects.filter(kind=Question.Kind.CHOICE).exclude(payload__has_key="options").exclude(testvariantquestion__isnull=False).exclude(testanswer__isnull=False)
        stale.delete()
        self.stdout.write(self.style.SUCCESS(f"Import yakunlandi: {len(topics)} mavzu; {Question.objects.count()} savol yozuvi; 20 ta MS variant ({variant_counts['ms'][0]} topshiriq); 20 ta AT variant ({variant_counts['at'][0]} topshiriq)."))
