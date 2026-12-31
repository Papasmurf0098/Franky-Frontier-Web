"""Current configured source-family evidence is separate from historical publisher labels."""
import shutil
import unittest
from .helpers import FIXED_NOW,temp_store
from . import test_dashboard_logic as dashboard


class ConfiguredFamilyPublication(unittest.TestCase):
    def test_exact_config_labels_no_historical_inference(self):
        store=temp_store(self)
        configs=[{"name":"A","url":"https://a.test/feed","company":"Group"},
                 {"name":"B","url":"https://b.test/feed","company":"Group"},
                 {"name":"C","url":"https://c.test/feed","company":None},
                 {"name":"D","url":"https://d.test/feed","company":"  invalid"},
                 {"name":"Retired","url":"https://r.test/feed","company":"Group","enabled":False}]
        data=store.dashboard_data(observation_sources=configs,include_configured_sources=True,as_of=FIXED_NOW)
        labels={x["name"]:x.get("configured_family") for x in data["sources"]}
        self.assertEqual(labels,{"A":"Group","B":"Group","C":None,"D":None})


@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class ConfiguredFamilyUI(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_multiple_current_config_sources_exact_family_predicate(self):
        self.check(r"""
          const rows=[{name:"A",status:"ok",configured_family:"Group"},{name:"B",status:"error",configured_family:"Group"},
                      {name:"C",status:"ok",configured_family:"Single"},{name:"Group topic",status:"ok"}];
          assert.equal(sourceConfiguredFamily(rows[0]),"Group");
          assert.equal(sourceConfiguredFamily(rows[3]),"");
          state.sources=rows;
          assert.equal(configuredFamilySize("Group"),2);assert.equal(configuredFamilySize("Single"),1);
          assert.deepEqual(sourceFamilyChoices(rows,rows,""),[["All configured sources (4)",""],["Group (2)","Group"]]);
          assert.deepEqual(selectSourceHealth(rows,"",true,false,"",Date.now(),"health","",null,"Group").map(x=>x.name),["B"]);
          assert.deepEqual(selectSourceHealth(rows,"",false,false,"",Date.now(),"health","",null,"Group").map(x=>x.name),["B","A"]);
          assert.match(radarFamilyHealthAction({company:"Group"}),/data-source-family-health="Group"/);
          assert.equal(radarFamilyHealthAction({company:"Group topic"}),"");
          assert.equal(radarFamilyHealthAction({company:"Single"}),"");
        """)
    def test_prospective_family_choices_respect_other_filters(self):
        self.check("""
          const rows=[{name:"A",configured_family:"Group"},{name:"B",configured_family:"Group"},{name:"C",configured_family:"Single"}];
          const choices=sourceFamilyChoices(rows,[rows[1]],"Single");
          assert.deepEqual(choices,[["All configured sources (1)",""],["Group (1)","Group"],["Single (0)","Single"]]);
          assert.deepEqual(sourceFamilyChoices(rows,rows,"Missing").at(-1),["Missing (not configured)","Missing"]);
        """)
