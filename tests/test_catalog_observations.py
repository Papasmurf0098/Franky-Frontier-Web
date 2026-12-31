"""A later normal Hub listing observation is not a new article or scored revision."""
import json
import shutil
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from franky.scanner import run_scan, load_sources
from franky.site import build_site
from franky.state import save, restore
from franky.store import Store
from franky.timeutil import iso
from .helpers import FIXED_NOW,FIXED_TODAY,FakeSite,quick_fetcher,temp_store
from .test_api_sources import ROBOTS_OK,JSON_HEADERS,api_source
from . import test_dashboard_logic as dashboard

MODEL="https://huggingface.co/synthetic/model-gguf"
NAME="Hugging Face: Trending GGUF"

def model(**values):
    row={"id":"synthetic/model-gguf","createdAt":"2026-11-03T10:00:00Z",
         "likes":400,"downloads":2000,"tags":["gguf","license:mit"]}
    row.update(values)
    return row

class CatalogObservations(unittest.TestCase):
    def setUp(self):
        self.store=temp_store(self)
        self.site=FakeSite(dict(ROBOTS_OK));self.addCleanup(self.site.close)
        self.source=api_source(self.site.base+"/models",name=NAME,adapter="hugging_face_models",
                               company="Hugging Face",wire_only=True,desk="Releases",cadence_hours=1,max_items=2)

    def scan(self,rows,now,source=None):
        chosen=source or self.source
        self.site.routes[chosen["url"].split(self.site.base)[1]]=(200,json.dumps(rows),JSON_HEADERS)
        return run_scan(self.store,[chosen],fetcher=quick_fetcher(),now=now,today=FIXED_TODAY)

    def raw(self):
        with self.store.reader() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM headlines")], [dict(row) for row in conn.execute("SELECT * FROM seen_items")]

    def exported(self,now,config=None):
        return self.store.dashboard_data(observation_sources=config or [self.source],as_of=now)["headlines"]

    def test_gate_license_task_and_missing_refresh_without_rewriting_original(self):
        first=self.scan([model()],FIXED_NOW)
        self.assertEqual(first["headlines"],1)
        baseline=self.raw()
        later=FIXED_NOW+timedelta(hours=2)
        result=self.scan([model(gated=False,pipeline_tag="text-to-speech",library_name="mlx",likes=900)],later)
        self.assertEqual((result["headlines"],result["findings"],result["updated"]),(0,0,0))
        self.assertEqual(self.raw(),baseline)
        row=self.exported(later)[0]
        self.assertEqual(row["catalog_observation"],{"observed_at":iso(later),"license":"mit",
            "license_conflict":False,"gate":"not_gated","task":"text-to-speech","library":"mlx"})
        self.assertEqual(row["later_observed_at"],"")
        next_time=later+timedelta(hours=2)
        result=self.scan([model(tags=["gguf","license:apache-2.0"],gated="manual")],next_time)
        self.assertEqual((result["headlines"],result["findings"],result["updated"]),(0,0,0))
        self.assertEqual(self.raw(),baseline)
        row=self.exported(next_time)[0]
        self.assertEqual(row["catalog_observation"]["license"],"apache-2.0")
        self.assertEqual(row["catalog_observation"]["gate"],"manual")
        self.assertEqual(row["catalog_observation"]["task"],"")
        self.assertIn("license mit",row["summary"])
        end=next_time+timedelta(hours=2)
        self.scan([model(tags=["gguf"])],end)
        self.assertEqual(self.exported(end)[0]["catalog_observation"]["gate"],"")
        self.assertEqual(self.exported(end)[0]["catalog_observation"]["license"],"")
        self.assertEqual(self.raw(),baseline)
        self.assertEqual(self.site.hits("/models"),4)
        self.assertEqual({path for path,_ in self.site.requests},{"/robots.txt","/models"})

    def test_observation_beyond_news_cap_and_other_source_cannot_overwrite(self):
        self.scan([model(gated=False)],FIXED_NOW)
        later=FIXED_NOW+timedelta(hours=2)
        self.scan([model(id="synthetic/other-one"),model(id="synthetic/other-two"),model(gated="manual")],later)
        row=next(row for row in self.exported(later) if row["url"]==MODEL)
        self.assertEqual(row["catalog_observation"]["gate"],"manual")
        other=dict(self.source,url=self.site.base+"/other",name="Hugging Face: Trending models")
        end=later+timedelta(hours=2)
        self.scan([model(gated=False)],end,other)
        row=next(row for row in self.exported(end,[self.source,other]) if row["url"]==MODEL)
        self.assertEqual(row["catalog_observation"]["gate"],"manual")
        self.assertEqual(row["catalog_observation"]["observed_at"],iso(later))
        self.assertNotIn("catalog_observation",next(row for row in self.exported(end,[dict(self.source,enabled=False),other]) if row["url"]==MODEL))

    def test_duplicate_conflicting_raw_metadata_cannot_select_arbitrary_record(self):
        self.scan([model(gated=False)],FIXED_NOW)
        later=FIXED_NOW+timedelta(hours=2)
        self.scan([model(gated="manual",tags=["gguf","license:apache-2.0"]),model(gated=False)],later)
        row=self.exported(later)[0]
        self.assertEqual(row["catalog_observation"]["observed_at"],iso(FIXED_NOW))
        self.assertEqual(row["catalog_observation"]["gate"],"not_gated")
        self.assertIn("license mit",row["summary"])

    def test_persistence_and_future_timing_guard(self):
        self.scan([model(gated="auto")],FIXED_NOW)
        save(self.store);restore(self.store.data_dir);self.store=Store(self.store.data_dir)
        self.assertEqual(self.exported(FIXED_NOW)[0]["catalog_observation"]["gate"],"auto")
        self.assertNotIn("catalog_observation",self.exported(FIXED_NOW-timedelta(seconds=1))[0])
        with TemporaryDirectory() as tmp:
            out=build_site(self.store,Path(__file__).resolve().parents[1]/"site",Path(tmp)/"dist",sources=[self.source],now=FIXED_NOW)
            row=json.loads((out/"data.json").read_text())["headlines"][0]
            self.assertEqual(row["catalog_observation"]["observed_at"],iso(FIXED_NOW))
            self.assertNotIn("source_url",row["catalog_observation"])

    def test_radar_score_capture_and_watch_history_do_not_move_on_catalog_change(self):
        config=load_sources(Path(__file__).resolve().parents[1]/"config"/"sources.json")
        chosen=next(row for row in config if row["name"]==NAME)
        self.source=dict(chosen,url=self.site.base+"/models",cadence_hours=1)
        initial=self.scan([model(likes=1200)],FIXED_NOW)
        self.assertEqual(initial["findings"],1,initial["summary"])
        with self.store.reader() as conn:
            before={table:[dict(row) for row in conn.execute("SELECT * FROM "+table)]
                    for table in ("headlines","findings","watchlist","seen_items")}
        later=FIXED_NOW+timedelta(hours=2)
        result=self.scan([model(tags=["gguf","license:apache-2.0"],gated=False,likes=2200)],later)
        self.assertEqual((result["headlines"],result["findings"],result["updated"],result["watchlist"]),(0,0,0,0))
        with self.store.reader() as conn:
            after={table:[dict(row) for row in conn.execute("SELECT * FROM "+table)]
                   for table in before}
        self.assertEqual(before,after)
        public=self.store.dashboard_data(observation_sources=[self.source],as_of=later)
        self.assertEqual(public["findings"][0]["catalog_observation"],public["headlines"][0]["catalog_observation"])
        self.assertEqual(public["findings"][0]["catalog_observation"]["gate"],"not_gated")
        self.assertEqual(public["findings"][0]["catalog_observation"]["license"],"apache-2.0")

    def test_304_failure_and_absence_do_not_refresh_then_wire_retention_prunes(self):
        # 304 is only valid when the previous successful representation supplied
        # a validator and the next request actually sent it.
        validator='"catalog-v1"'
        self.site.routes["/models"]=(200,json.dumps([model(gated="manual")]),{**JSON_HEADERS,"ETag":validator})
        run_scan(self.store,[self.source],fetcher=quick_fetcher(),now=FIXED_NOW,today=FIXED_TODAY)
        later=FIXED_NOW+timedelta(hours=2)
        def unchanged(handler):
            return (304,"",JSON_HEADERS) if handler.headers.get("If-None-Match")==validator else (412,"Missing validator",JSON_HEADERS)
        self.site.routes["/models"]=unchanged
        result=run_scan(self.store,[self.source],fetcher=quick_fetcher(),now=later,today=FIXED_TODAY)
        self.assertEqual(result["sources"][0]["status"],"not_modified")
        self.assertEqual(self.site.requests[-1][1].get("If-None-Match"),validator)
        self.assertEqual(self.exported(later)[0]["catalog_observation"]["observed_at"],iso(FIXED_NOW))
        failed=later+timedelta(hours=2)
        self.site.routes["/models"]=(500,"error",JSON_HEADERS)
        run_scan(self.store,[self.source],fetcher=quick_fetcher(),now=failed,today=FIXED_TODAY)
        self.assertEqual(self.exported(failed)[0]["catalog_observation"]["observed_at"],iso(FIXED_NOW))
        end=FIXED_NOW+timedelta(days=31)
        self.site.routes["/models"]=(200,"[]",JSON_HEADERS)
        run_scan(self.store,[self.source],fetcher=quick_fetcher(),now=end,today=end.date())
        self.assertEqual(self.exported(end),[])
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM catalog_observations").fetchone()[0],0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM seen_items").fetchone()[0],1)

    def test_excluded_result_and_ambiguous_configuration_never_export_observation(self):
        self.scan([model(gated=False)],FIXED_NOW)
        later=FIXED_NOW+timedelta(hours=2)
        excluded=dict(self.source,exclude_keywords=["synthetic"])
        self.scan([model(gated="manual")],later,excluded)
        self.assertEqual(self.exported(later)[0]["catalog_observation"]["gate"],"not_gated")
        ambiguous=[self.source,dict(self.source,url=self.site.base+"/ambiguous")]
        self.assertNotIn("catalog_observation",self.exported(later,ambiguous)[0])
        with self.store.transaction() as conn:
            conn.execute("UPDATE catalog_observations SET metadata='not JSON' WHERE url=?",(MODEL,))
        self.assertNotIn("catalog_observation",self.exported(later)[0])

    def test_owner_transfer_does_not_attach_new_catalog_to_original_wire(self):
        self.scan([model(gated=False)],FIXED_NOW)
        later=FIXED_NOW+timedelta(hours=2)
        second=dict(self.source,url=self.site.base+"/other",name="Hugging Face: Trending models",wire_only=False)
        # A previously verified independent Radar promotion can change the
        # ledger owner without changing the first publisher's Wire row.
        with self.store.transaction() as conn:
            conn.execute("UPDATE seen_items SET source_url=?,outcome='stored' WHERE url=?",(second["url"],MODEL))
            conn.execute("""INSERT INTO findings(finding_id,source_url,run_id,first_run_id,date,captured_at,headline,source_name,priority,score)
                        VALUES('f',?,'r','r','2026-11-03',?,'Synthetic',?,'Medium',3.0)""",(MODEL,iso(later),second["name"]))
        self.scan([model(gated="manual")],later,second)
        data=self.store.dashboard_data(observation_sources=[self.source,second],as_of=later)
        self.assertNotIn("catalog_observation",data["headlines"][0])
        self.assertEqual(data["findings"][0]["catalog_observation"]["gate"],"manual")
        with self.store.reader() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM catalog_observations").fetchone()[0],1)

    def test_catalog_raw_types_and_exact_repo_identity_are_bounded(self):
        from franky.catalog import catalog_candidates
        from franky.adapters import hugging_face_models
        rows=[model(gated=0,pipeline_tag="<script>",library_name="x"*65,
                    tags=["gguf","license:mit","license:apache-2.0"]),
              model(id="synthetic/model.git",gated=False),
              model(id="synthetic/other",modelId="synthetic/different",gated=False),
              model(id="synthetic/private",private=True,gated=False)]
        candidates=catalog_candidates(self.source,rows,hugging_face_models(rows))
        self.assertEqual(list(candidates),[MODEL])
        self.assertEqual(candidates[MODEL],{"license":"","license_conflict":True,"gate":"","task":"","library":""})


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class CatalogObservationUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check

    def test_latest_catalog_is_separate_and_controls_discovery_not_capture(self):
        self.check("""
          const old="2026-11-03T10:00:00Z",later="2026-11-04T11:00:00Z";
          const raw={finding_id:"one",source_name:"Hugging Face: Trending GGUF",source_url:"https://huggingface.co/synthetic/model-gguf",
            date:"2026-11-03",captured_at:old,summary:"Trending GGUF model on Hugging Face, license mit.",
            notes:"3 likes and 5 downloads on Hugging Face",catalog_observation:{observed_at:later,license:"apache-2.0",
              license_conflict:false,gate:"manual",task:"text-to-speech",library:"mlx"}};
          const item=normalizeFindings([raw],3,later)[0];
          assert.equal(hubModelEvidence(item).license,"mit");
          assert.equal(effectiveHubEvidence(item).license,"apache-2.0");
          assert.equal(effectiveHubEvidence(item).gating,"manual approval");
          assert.equal(catalogTaskTag(item),"text-to-speech");
          assert.match(hubModelDetail(item),/Latest recorded catalog observation/);
          assert.match(hubModelDetail(item),/license mit|>mit</i);
          assert.match(hubModelDetail(item),/apache-2.0/);
          assert.match(hubModelDetail(item),/2026-11-04T11:00:00Z/);
          assert.equal(item.date,"2026-11-03");
          state.filters={...RADAR_DEFAULT_FILTERS};
          assert.match(cardHtml(item),/At capture:/);
          assert.match(cardHtml(item),/Latest recorded Hub metadata/);
          assert.match(cardHtml(item),/apache-2.0/);
          assert.match(cardHtml(item),/Capture notes:/);
          state.findings=[item];state.filters={...RADAR_DEFAULT_FILTERS,license:"tag:apache-2.0",gate:"gated",task:"tts"};
          const selection=selectRadarRows([item],"");
          assert.equal(selection.matches.length,1);
          assert.equal(selection.gateObserved,1);
          assert.equal(selection.gateCaptureOnly,0);
          state.filters.license="tag:mit";assert.equal(selectRadarRows([item],"").matches.length,0);
          assert.equal(effectiveHubEvidence(normalizeFindings([raw],2,later)[0]).license,"mit");
          assert.equal(effectiveHubEvidence(normalizeFindings([raw],3,old)[0]).license,"mit");
          assert.equal(effectiveHubEvidence(normalizeFindings([{...raw,catalog_observation:{...raw.catalog_observation,gate:"arbitrary"}}],3,later)[0]).license,"mit");
        """)

    def test_latest_missing_is_not_old_ungated_and_wire_keeps_original_event(self):
        self.check("""
          const old="2026-11-03T10:00:00Z",later="2026-11-04T11:00:00Z";
          const raw={url:"https://huggingface.co/synthetic/model-gguf",source_name:"Hugging Face: Trending GGUF",
            headline:"Synthetic model",date:"2026-11-03",published_at:old,captured_at:old,desk:"Releases",
            summary:"Trending GGUF model on Hugging Face, license mit.",signal:"3 likes and 5 downloads on Hugging Face; access gate: explicitly not gated",
            catalog_observation:{observed_at:later,license:"",license_conflict:false,gate:"",task:"",library:""}};
          const item=normalizeHeadlines([raw],3,later)[0];
          assert.equal(hubModelEvidence(item).gating,"explicitly not gated");
          assert.equal(effectiveHubEvidence(item).gating,"");
          assert.equal(effectiveHubEvidence(item).license,"");
          assert.equal(item.when,Date.parse(old));assert.equal(item.laterObservedAt,"");
          assert.match(deskItem(item,true),/At capture:/);
          assert.match(deskItem(item,true),/Catalog observed/);
          assert.match(deskItem(item,true),/Gate: Not recorded/);
          assert.match(deskItem(item,true),/Capture signal:/);
          state.filters={...RADAR_DEFAULT_FILTERS};
          const findings=normalizeFindings([{...raw,source_url:raw.url,finding_id:"one"},{...raw,source_url:raw.url,finding_id:"two",catalog_observation:null}],3,later);
          const selection=selectRadarRows(findings,"");
          assert.equal(selection.gateObserved,1);assert.equal(selection.gateCaptureOnly,1);
          assert.doesNotMatch(deskItem(normalizeHeadlines([raw],2,later)[0],true),/Catalog observed/);
          assert.match(wireCatalogNote(item),/not verified rights or availability/);
          const bad={...raw,source_name:"Other"};

          assert.equal(normalizeHeadlines([bad],3,later)[0].catalogObservation,null);
        """)

    def test_same_time_observation_is_capture_not_later_and_never_duplicate_detail(self):
        self.check("""
          const time="2026-11-03T10:00:00Z";
          const raw={finding_id:"one",source_name:"Hugging Face: Trending GGUF",source_url:"https://huggingface.co/synthetic/model-gguf",
            date:"2026-11-03",captured_at:time,summary:"Trending GGUF model on Hugging Face, license mit.",
            catalog_observation:{observed_at:time,license:"mit",license_conflict:false,gate:"not_gated",task:"text-to-speech",library:"mlx"}};
          const item=normalizeFindings([raw],3,time)[0];
          assert.equal(item.catalogObservation.isLater,false);
          assert.equal(effectiveHubEvidence(item).gating,"explicitly not gated");
          assert.match(hubModelDetail(item),/Model catalog at capture/);
          assert.doesNotMatch(hubModelDetail(item),/Latest recorded catalog observation/);
          assert.equal(hubModelDetail(item).split("<dt>License tag</dt>").length-1,1);
          state.findings=[item];state.filters={...RADAR_DEFAULT_FILTERS};
          const selection=selectRadarRows([item],"");
          assert.equal(selection.gateObserved,0);assert.equal(selection.gateCaptureOnly,1);
          assert.match(activeLicenseNote(item),/Recorded Hub metadata at capture/);
          assert.match(taskEvidence(item)[0].field,/Catalog task tag/);
        """)
