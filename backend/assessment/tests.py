import json
from pathlib import Path
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from accounts.models import User
from accounts.telegram import verify_init_data
from learning.models import Section, Topic
from .models import Question, TestVariant, TestResult
from learning.management.commands.import_legacy import digest, normalize_question

ROOT=Path(__file__).resolve().parents[2]
LEGACY=json.loads((ROOT/"legacy"/"export.json").read_text(encoding="utf-8"))

class ImportIntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls): call_command("import_legacy",verbosity=0)
    def test_legacy_inventory_and_fixed_variants_match(self):
        self.assertEqual(Topic.objects.count(),41)
        ms=Section.objects.get(code="ms"); at=Section.objects.get(code="at")
        self.assertEqual(ms.variants.count(),20); self.assertEqual(at.variants.count(),20)
        self.assertTrue(all(v.items.count()==45 for v in ms.variants.all()))
        self.assertTrue(all(v.items.filter(is_addon=False).count()==40 and v.items.filter(is_addon=True).count()==10 for v in at.variants.all()))
        for code,raw_variants in (("ms",LEGACY["certificate"]["ms"]),("at",[core+extra for core,extra in zip(LEGACY["certificate"]["at"],LEGACY["certificate"]["atPedagogy"])])):
            for number,raw_items in enumerate(raw_variants,1):
                variant=Section.objects.get(code=code).variants.get(number=number)
                imported=list(variant.items.select_related("question").order_by("position"))
                self.assertEqual(len(imported),len(raw_items))
                for row,raw_item in zip(imported,raw_items):
                    kind,stem,payload,answer,_=normalize_question(raw_item)
                    self.assertEqual((row.question.kind,row.question.stem,row.question.payload,row.question.answer_data),(kind,stem,payload,answer))
                    self.assertEqual(list(row.question.answer_options.values_list("body","is_correct")),[(o["h"],o["ok"]) for o in raw_item.get("opts",[])])
        raw=LEGACY["certificate"]["ms"][0][0]
        body={"kind":"choice","stem":raw["q"],"payload":{"gid":raw["gid"],"level":raw["lv"],"context":raw.get("ctx",""),"figure":raw.get("fig",""),"parts":[],"options":[o["h"] for o in raw["opts"]]},"answer":{"choice":next(i for i,o in enumerate(raw["opts"]) if o["ok"])},"explanation":raw.get("e","")}
        question=Question.objects.get(source_key=digest(body))
        self.assertEqual(question.stem,raw["q"])
        self.assertEqual(question.answer_data["choice"],next(i for i,o in enumerate(raw["opts"]) if o["ok"]))
    def test_import_is_idempotent(self):
        counts=(Question.objects.count(),Topic.objects.count(),TestVariant.objects.count())
        call_command("import_legacy",verbosity=0)
        self.assertEqual(counts,(Question.objects.count(),Topic.objects.count(),TestVariant.objects.count()))

@override_settings(SECURE_SSL_REDIRECT=False)
class AssessmentApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_legacy",verbosity=0)
        cls.user=User.objects.create_user(username="learner",telegram_id=987654,first_name="O‘quvchi",status="approved")
        cls.other=User.objects.create_user(username="other",telegram_id=987655,status="approved")
    def setUp(self):
        self.client=APIClient(); self.client.force_authenticate(self.user)
    def test_answers_stay_private_and_results_are_owner_scoped(self):
        ms=Section.objects.get(code="ms")
        response=self.client.post(f"/api/tests/{ms.pk}/start/",{},format="json")
        self.assertEqual(response.status_code,201)
        attempt_id=response.data["attempt_id"]; first=response.data["questions"][0]
        self.assertNotIn("answer_data",first["question"])
        self.assertNotIn("correct",json.dumps(first["question"]))
        row=self.user.attempts.get(pk=attempt_id).answers.get(position=1)
        correct=row.question.answer_data["choice"]
        saved=self.client.post(f"/api/attempts/{attempt_id}/answers/",{"position":1,"response":{"choice":correct}},format="json")
        self.assertEqual(saved.status_code,200)
        result=self.client.post(f"/api/attempts/{attempt_id}/finish/",{},format="json")
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.data["correct"],1)
        self.assertEqual(result.data["max_score"],75)
        self.assertTrue(TestResult.objects.filter(user=self.user).exists())
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/results/{result.data['id']}/").status_code,404)

    def test_explicitly_denies_admin_apis_to_learner(self):
        self.assertEqual(self.client.get("/api/admin/users/").status_code,403)

    def test_random_certificate_and_attestation_follow_source_blueprint(self):
        ms=Section.objects.get(code="ms"); r=self.client.post(f"/api/tests/{ms.pk}/start/",{},format="json")
        self.assertEqual(r.status_code,201); qs=[x["question"] for x in r.data["questions"]]
        self.assertEqual(len(qs),45)
        self.assertEqual(sum(q["kind"]=="open" for q in qs),10)
        self.assertEqual(sum("match_item" in q["payload"] for q in qs),3)
        at=Section.objects.get(code="at"); r=self.client.post(f"/api/tests/{at.pk}/start/",{"include_pedagogy":True},format="json")
        self.assertEqual(r.status_code,201); qs=[x["question"] for x in r.data["questions"]]
        self.assertEqual(len(qs),50)
        attempt=self.user.attempts.get(pk=r.data["attempt_id"])
        self.assertEqual(attempt.answers.filter(question__topic__source_id=40).count(),5)
        self.assertEqual(attempt.answers.filter(question__topic__source_id=41).count(),10)

@override_settings(TELEGRAM_BOT_TOKEN="test-token",TELEGRAM_INITDATA_MAX_AGE=3600)
class TelegramInitDataTests(TestCase):
    def test_valid_signed_data_and_tamper_rejection(self):
        import hashlib,hmac,time
        from urllib.parse import urlencode
        token="test-token"; pairs={"auth_date":str(int(time.time())),"query_id":"q1","user":json.dumps({"id":42},separators=(",",":"))}
        check="\n".join(f"{k}={v}" for k,v in sorted(pairs.items()))
        secret=hmac.new(b"WebAppData",token.encode(),hashlib.sha256).digest(); pairs["hash"]=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
        raw=urlencode(pairs)
        self.assertIsNotNone(verify_init_data(raw))
        self.assertIsNone(verify_init_data(raw.replace("q1","forged")))
