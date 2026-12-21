import asyncio, subprocess, time
from playwright.async_api import async_playwright
PK='/tmp/pk'; res=[]
def ok(n,c,i=''):
    res.append(bool(c));print('PASS' if c else 'FAIL',n,'' if c else str(i)[:600])
MOCK="""(()=>{const L=localStorage,SS=sessionStorage;const load=()=>JSON.parse(L.getItem('mock.store')||'{}');let cb=null;
window.FIREBASE_CONFIG={apiKey:'test',authDomain:'test',projectId:'test'};
function GoogleAuthProvider(){this.setCustomParameters=()=>{}}
const cur=()=>JSON.parse(SS.getItem('mock.user')||'null');
const auth={onAuthStateChanged(f){cb=f;setTimeout(()=>f(cur()),50)},async signInWithPopup(){SS.setItem('mock.user',JSON.stringify({uid:'u1',displayName:'Test User',email:'t@x.com',photoURL:''}));cb(cur())},async signOut(){SS.removeItem('mock.user');cb(null)}};
const fs={collection:c=>({doc:id=>({get:async()=>{const s=load();return{exists:!!s[id],data:()=>s[id]}},set:async d=>{const s=load();s[id]={...JSON.parse(JSON.stringify(d)),log:(s[id]||{}).log||[]};L.setItem('mock.store',JSON.stringify(s));window.__sets=(window.__sets||0)+1},collection:n=>({add:async e=>{const s=load();s[id]=s[id]||{};s[id].log=(s[id].log||[]).concat([e]);L.setItem('mock.store',JSON.stringify(s))}})})})};
window.firebase={apps:[],initializeApp(){this.apps.push(1)},auth:Object.assign(()=>auth,{GoogleAuthProvider}),firestore:()=>fs};})()"""
async def main():
  srv=subprocess.Popen(['python3','-m','http.server','8766','--bind','127.0.0.1'],cwd='/home/claude/magician-blockly-simulator',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
  try:
   async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    ctx=await br.new_context(viewport={'width':1500,'height':900}); await ctx.add_init_script(MOCK)
    async def route(r):
        u=r.request.url; await r.fulfill(path=PK+'/three/package/'+u.split('three@0.147.0/',1)[1])
    await ctx.route('https://cdn.jsdelivr.net/**',route)
    ctx.set_default_timeout(8000); pg=await ctx.new_page(); errs=[];pg.on('pageerror',lambda e:errs.append(str(e))); E=pg.evaluate
    await pg.goto('http://127.0.0.1:8766/index.html'); await pg.wait_for_function('window.__sim'); await pg.wait_for_timeout(400)
    blocked=await E("(()=>{const b=document.getElementById('bStart').getBoundingClientRect();return document.elementFromPoint(b.x+b.width/2,b.y+b.height/2).closest('#gate')!==null})()")
    ok('website, not signed in: sign-in screen covers the simulator',await pg.is_visible('#gate.on') and blocked and await E('__sim.GATED'))
    await pg.screenshot(path='/home/claude/tests/v12_gate.png')
    await pg.click('#gBtn'); await pg.wait_for_selector('#gate.on',state='hidden')
    ok('after Google sign-in the simulator opens and shows the user',await pg.inner_text('#uName')=='Test User' and await pg.is_visible('#bSignOut'))
    await E("__sim.loadXml(__sim.EX.square)"); x=await E("__sim.xmlText()")
    await E("()=>{__sim.editCube(0)}"); await pg.wait_for_selector("#dlg.on"); await pg.fill('#cqX','300'); await pg.fill('#cqY','-150'); await pg.fill('#cqZ','-35'); await pg.click('#dr .pr')
    await E("__sim.applySize('side',520)"); await pg.wait_for_timeout(1600)
    ok('program and cubes are saved to the account',(await E("JSON.parse(localStorage.getItem('mock.store')).u1.xml"))==x)
    await pg.reload(); await pg.wait_for_function('window.__sim'); await pg.wait_for_selector('#gate.on',state='hidden',timeout=5000); await pg.wait_for_timeout(300)
    c0=await E("__sim.cubes()[0]")
    ok('reload while signed in: continues with the same program and cubes',(await E("__sim.xmlText()"))==x and c0['x']==300 and c0['y']==-150,c0)
    ok('reload: windows start at the default sizes',(await E("document.getElementById('side').offsetWidth"))==330)
    await pg.click('#bSignOut'); await pg.wait_for_selector('#gate.on')
    ok('Sign out: back to the sign-in screen, workspace cleared',(await E("__sim.ws.getAllBlocks().length"))==0)
    await pg.reload(); await pg.wait_for_function('window.__sim'); await pg.wait_for_timeout(500)
    ok('reload while signed out: stays on the sign-in screen',await pg.is_visible('#gate.on'))
    await pg.click('#gBtn'); await pg.wait_for_selector('#gate.on',state='hidden')
    ok('signing in again brings the saved program back',(await E("__sim.xmlText()"))==x)
    await E("__sim.setSim(20)"); await pg.click('#bStart'); await pg.wait_for_timeout(2500)
    st=await E("JSON.parse(localStorage.getItem('mock.store')).u1")
    types=[e['type'] for e in st.get('log',[])]
    ok('activity log records sign-in, sign-out and runs; profile has email and name',{'sign_in','sign_out','run'}<=set(types) and st.get('email')=='t@x.com' and st.get('displayName')=='Test User',(types,st.get('email')))
    ok('no JS errors',not errs,errs)
    # offline copy and claude.ai copy have no sign-in even with a config
    fp=await ctx.new_page(); await fp.goto('file:///home/claude/magician-blockly-simulator/index.html'); await fp.wait_for_function('window.__sim'); await fp.wait_for_timeout(300)
    ok('offline copy (file://) opens without sign-in',not await fp.is_visible('#gate.on'))
    await br.close()
  finally: srv.terminate()
  print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
