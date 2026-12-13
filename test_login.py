"""A login in front of the tail that stops taking the page's session: the real request JS against synthetic replies."""
import json
from pathlib import Path
import re
import subprocess


JS = (Path(__file__).parent / "web/view.js").read_text()
FETCH = re.search(r"^const F=.*?\n.*?\n", JS, re.M).group()
NOTE = re.search(r"^let gone=false;.*?\nfunction cnote\(.*?\n", JS, re.M | re.S).group().replace(
    "$('reload').onclick=()=>location.reload();", "")
POST = JS[JS.index("async function post(path,body){"):JS.index("let askedNotify=")]
GONE = re.search(r"^const GONE=.*$", JS, re.M).group()

HARNESS = r"""
const assert=require('node:assert/strict'), vm=require('node:vm');
function page(){
  const context=vm.createContext({assert,URL});
  vm.runInContext(`
    const nodes=new Map(), $=id=>{if(!nodes.has(id))nodes.set(id,{hidden:true,textContent:''});return nodes.get(id)};
    const FZ=null, OPT={}, BASE='', RO='', state=$('state'), cnotes=$('cnotes'), B={classList:new Set()};
    const location={href:'https://tail.example.com/?session=s'};
    let reply=null;
    const calls=[], fetch=async(u,init)=>{calls.push(init||{});return typeof reply==='function'?reply(init||{}):reply};
    const res=(status,body,{type='basic',ct='',redirected=false,url='https://tail.example.com/stop'}={})=>({status,ok:status<300,
      type,redirected,url,headers:{get:k=>k.toLowerCase()==='content-type'?ct:null},
      json:async()=>{if(!/json/.test(ct))throw new SyntaxError('not json');return body}});
  `+GONE_SOURCE+FETCH_SOURCE+NOTE_SOURCE+POST_SOURCE,context);
  return code=>vm.runInContext(code,context);
}
(async()=>{
TEST_BODY
})().catch(err=>{console.error(err);process.exitCode=1});
""".replace("GONE_SOURCE", json.dumps(GONE + "\n")).replace("FETCH_SOURCE", json.dumps(FETCH)).replace(
    "NOTE_SOURCE", json.dumps(NOTE)).replace("POST_SOURCE", json.dumps(POST))


def run_js(body):
    result = subprocess.run(["node", "-e", HARNESS.replace("TEST_BODY", body)],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr


def test_non_json_401_from_post_raises_session_expired():
    run_js(r"""
      const p=page();
      p(`reply=res(401,null)`);   // a login proxy: 401, empty body, no content type
      const err=await p(`post('/stop',{session:'s'}).then(()=>null,e=>e)`);
      assert(err&&err.expired);assert.equal(err.status,401);assert.equal(err.message,p('GONE'));
      p(`assert.equal(gone,true);assert.equal($('gone').hidden,false);assert.equal(state.textContent,'login expired');assert(B.classList.has('gone'))`);
      // the per-action "Couldn't stop: HTTP 401" note gives way to the banner
      p(`cnote("Couldn't stop: HTTP 401",true);assert.equal(cnotes.textContent,'')`);
    """)


def test_other_refusals_also_raise_it():
    for setup in ["reply=res(403,null,{ct:'text/html'})",
                  "reply=res(401,null,{ct:'text/plain; charset=utf-8'})",   # the tail's own login
                  "reply=res(200,null,{ct:'text/html',redirected:true,url:'https://sso.example.net/login'})",
                  "reply=res(0,null,{type:'opaqueredirect'})"]:
        run_js(r"""
          const p=page();p(`SETUP`);
          const err=await p(`F('queue?session=s').then(()=>null,e=>e)`);
          assert(err&&err.expired);p(`assert.equal($('gone').hidden,false)`);
        """.replace("SETUP", setup))


def test_redirect_to_a_login_without_cors_raises_it():
    run_js(r"""
      const p=page();
      // asked not to follow, the browser hands back an opaque redirect; following it to a sign-in page on another
      // origin with no CORS headers rejects with a bare TypeError, which must not read as a network blip
      p(`reply=init=>{if(init.redirect==='manual')return res(0,null,{type:'opaqueredirect'});throw new TypeError('Failed to fetch')}`);
      const err=await p(`post('/stop',{session:'s'}).then(()=>null,e=>e)`);
      assert(err&&err.expired,String(err));
      p(`assert.equal(calls[0].redirect,'manual');assert.equal(calls[1].redirect,undefined);assert.equal(calls[1].method,'POST')`);
      p(`assert.equal($('gone').hidden,false)`);
    """)
    run_js(r"""
      const p=page();
      // a same-origin redirect still works: followed, read, nothing raised
      p(`reply=init=>init.redirect==='manual'?res(0,null,{type:'opaqueredirect'}):res(200,{rows:[]},{ct:'application/json',redirected:true,url:'https://tail.example.com/rows/'})`);
      assert.equal(await p(`F('rows').then(r=>r.json()).then(JSON.stringify)`),'{"rows":[]}');
      p(`assert.equal($('gone').hidden,true)`);
    """)
    run_js(r"""
      const p=page();
      // a plain network failure (server down, no redirect involved) stays a network error, not "login expired"
      p(`reply=()=>{throw new TypeError('Failed to fetch')}`);
      const err=await p(`F('rows').then(()=>null,e=>e)`);
      assert(err&&err.name==='TypeError'&&!err.expired,String(err));p(`assert.equal($('gone').hidden,true)`);
    """)


def test_tail_json_errors_and_same_origin_replies_stay_as_they_are():
    run_js(r"""
      const p=page();
      p(`reply=res(401,{error:'unauthorized'},{ct:'application/json'})`);
      let err=await p(`post('/stop',{session:'s'}).then(()=>null,e=>e)`);
      assert.equal(err.message,'unauthorized');assert(!err.expired);
      p(`reply=res(403,{error:'cross-origin blocked'},{ct:'application/json'})`);
      err=await p(`post('/say',{session:'s'}).then(()=>null,e=>e)`);
      assert.equal(err.message,'cross-origin blocked');
      p(`reply=res(500,null)`);
      err=await p(`post('/stop',{session:'s'}).then(()=>null,e=>e)`);
      assert.equal(err.message,'HTTP 500');
      p(`reply=res(200,{rows:[]},{ct:'application/json',redirected:true,url:'https://tail.example.com/rows'})`);
      assert.equal(await p(`F('rows').then(r=>r.json()).then(JSON.stringify)`),'{"rows":[]}');
      p(`assert.equal(gone,false);assert.equal($('gone').hidden,true);cnote('nope',true);assert.equal(cnotes.textContent,'nope')`);
    """)
