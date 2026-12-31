"""Exact documented URL/product mentions provide bounded, non-compatibility links."""
import shutil
import unittest
from . import test_dashboard_logic as dashboard

@unittest.skipUnless(shutil.which("node"),"JavaScript runtime unavailable")
class DirectGuideReferences(unittest.TestCase):
    check=dashboard.DashboardLogic.check
    def test_exact_url_priority_then_source_mentions_and_duplicate_protection(self):
        self.check(r"""
          const diff={id:"diffusers-js",name:"Diffusers.js",officialUrl:"https://github.com/huggingface/diffusers.js",references:[{label:"Launch",url:"https://huggingface.co/blog/diffusersjs"}]},
            ollama={id:"ollama",name:"Ollama"},doc={id:"docling",name:"Docling"},other={id:"other",name:"Generic AI"};
          state.tools=[diff,ollama,doc,other];
          const item={id:"F-one",sourceUrl:"https://huggingface.co/blog/diffusersjs",sourceName:"Hugging Face",headline:"Ollama and Docling",summary:"Diffusers.js"};
          const refs=directGuideReferences(item);
          assert.deepEqual(refs.map(x=>[x.id,x.evidence]),[["diffusers-js","Exact guide reference URL"],["ollama","Headline mention"]]);
          assert.match(refs[0].fragment,/#tools\?v=1&filter=id%3Adiffusers-js/);
          const none={...item,sourceUrl:"https://huggingface.co.evil.test/blog/diffusersjs",headline:"OllamaX and Docling_tools Generic AI",summary:"",notes:"Diffusers.js",atHomeUse:"Ollama"};
          assert.equal(directGuideReferences(none).length,0);
          assert.equal(directGuideReferences({...none,sourceUrl:"https://huggingface.co/blog/diffusersjs?different=1"}).length,0);
          assert.deepEqual(directGuideReferences({...none,headline:"Learn about Docling",summary:"Ollama"}).map(x=>x.evidence),["Headline mention","Summary mention"]);
          state.tools.push({...diff});assert.deepEqual(directGuideReferences(item).map(x=>x.id),["ollama","docling"]);
          state.tools=[diff];
          const exactOnly={...item,headline:"",summary:""};
          assert.equal(directGuideReferences(exactOnly).length,1);
          diff.references[0].url="https://huggingface.co/blog/different";
          assert.equal(directGuideReferences(exactOnly).length,0);
          diff.references[0].url="https://huggingface.co/blog/diffusersjs";
          state.tools=[diff,{...other,officialUrl:"https://huggingface.co/blog/diffusersjs"}];
          assert.equal(directGuideReferences({...item,headline:"",summary:""}).length,0);
        """)
    def test_radar_detail_compare_shortlist_uses_exact_guide_and_live_identity(self):
        self.check(r"""
          state.tools=[{id:"ollama",name:"Ollama"}];
          const item={id:"F-one",sourceUrl:"https://example.test/one",sourceName:"Publisher",headline:"Ollama update",summary:""};
          state.findings=[item];state.meta.generatedAt="edition-a";
          activeDetail={kind:"radar",id:item.id,sourceUrl:item.sourceUrl,sourceName:item.sourceName,edition:"edition-a"};
          const key=compareKey(item),filter="id:ollama";
          assert.match(directGuideMarkup(item,"detail"),/Related tool guide.*not verified compatibility/s);
          assert.match(compareCard({...item,score:4}),/data-workflow-filter="id:ollama"/);
          assert.equal(workflowReferenceTarget(key,filter,"detail"),item);
          assert.match(buildRadarShortlist([item]).text,/Related tool guide.*Headline mention/);
          state.compareMode=true;state.compareKeys=[key];
          assert.equal(workflowReferenceTarget(key,filter,"comparison"),item);
          activeDetail.edition="older";assert.equal(workflowReferenceTarget(key,filter,"detail"),null);
          state.findings=[{...item,headline:"No relevant product"}];assert.equal(workflowReferenceTarget(key,filter,"comparison"),null);
        """)
    def test_wire_exact_record_revalidation_and_copy(self):
        self.check(r"""
          state.tools=[{id:"ollama",name:"Ollama"}];
          const item={url:"https://example.test/wire",sourceName:"Publisher",headline:"Ollama update",summary:""};
          const key=wirePickKey(item),filter="id:ollama";
          state.headlines=[item];state.page="wire";
          assert.match(directGuideMarkup(item,"wire"),/data-guide-wire=/);
          assert.match(directGuideMarkup(item,"wire"),/data-workflow-filter="id:ollama"/);
          assert.equal(workflowReferenceTarget(key,filter,"wire"),item);
          assert.equal(currentWorkflowItem({from:"wire",key}),item);
          assert.match(buildWireReadingList({rows:[item]}).text,/Related tool guide.*Ollama/);
          state.wirePickKeys=[key];assert.match(buildChosenWireList().text,/Related tool guide.*Ollama/);
          state.headlines=[item,{...item}];assert.equal(workflowReferenceTarget(key,filter,"wire"),null);
          state.headlines=[{...item,headline:"Different product"}];
          assert.equal(workflowReferenceTarget(key,filter,"wire"),null);
        """)
