"""Share link: made by a signed-in user, opened without an account: see the blocks, run once, any edit -> sign-in screen."""
import asyncio, subprocess, time, base64, json, os
from playwright.async_api import async_playwright
PK='/tmp/pk'; res=[]; OUT='/home/claude/tests/share'; os.makedirs(OUT,exist_ok=True)
def ok(n,c,i=''): res.append(bool(c)); print('PASS' if c else 'FAIL',n,'' if c else str(i)[:700])
MOCK=open('/home/claude/magician-blockly-simulator/tests/mockfb.js').read(); U='http://127.0.0.1:8778/index.html'
async def main():
  srv=subprocess.Popen(['python3','-m','http.server','8778','--bind','127.0.0.1'],cwd='/home/claude/magician-blockly-simulator',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
  try:
   async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader']); errs=[]
    async def ctxt(uid,name,w=1366,h=768,touch=False):
        c=await br.new_context(viewport={'width':w,'height':h},has_touch=touch,is_mobile=touch); c.set_default_timeout(9000)
        await c.add_init_script(f"window.__googleUser={{uid:'{uid}',displayName:'{name}',email:'{name.lower()}@x.com'}};"+MOCK)
        await c.route('https://cdn.jsdelivr.net/**',lambda r: asyncio.ensure_future(r.fulfill(path=PK+'/three/package/'+r.request.url.split('three@0.147.0/',1)[1]))); return c
    async def page(c,url=U):
        g=await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); await g.goto(url); await g.wait_for_function('window.__sim'); await g.wait_for_timeout(700); return g
    gate=lambda g:g.is_visible('#gate.on'); X=lambda g:g.evaluate("__sim.xmlText().replace(/ id=\"[^\"]*\"/g,'')")
    c1=await ctxt('u1','Lior'); A=await page(c1); await A.click('#gBtn'); await A.wait_for_selector('#gate.on',state='hidden'); await A.wait_for_timeout(300)
    await A.click('#apps .app[data-a=Blockly]'); await A.wait_for_timeout(300)
    await A.evaluate("__sim.loadXml(__sim.EX.pick)"); src=await X(A); before=await A.evaluate("JSON.stringify(__sim.sceneState().cubes)")
    await A.evaluate("__sim.setSim(20)"); await A.click('#bStart'); await A.wait_for_function("document.getElementById('bStop').disabled",timeout=30000); await A.wait_for_timeout(300)
    after=await A.evaluate("JSON.stringify(__sim.sceneState().cubes)")
    await A.click('#bShare'); await A.wait_for_selector('#share:not([hidden])'); url=await A.input_value('#shUrl'); await A.screenshot(path=OUT+'/1_share.png')
    ok('Share makes a link; WhatsApp button carries it','#p=1' in url and 'wa.me' in await A.get_attribute('#shWa','href'),url[:80]); print('  link length',len(url))
    ok('the example run moved a cube (so the next check means something)',before!=after)
    # visitor without an account
    c2=await ctxt('u2','Dana'); G=await page(c2,url)
    ok('visitor sees Blockly with the same blocks, no sign-in screen',not await gate(G) and await G.is_visible('#guestBar') and (await X(G))==src and not await G.is_visible('#home.on'))
    ok('cubes stand where they stood before the run',(await G.evaluate("JSON.stringify(__sim.sceneState().cubes)"))==before)
    ok('no database or account was touched',await G.evaluate("Object.keys(localStorage).filter(k=>k==='mock.fs').length")==0)
    await G.screenshot(path=OUT+'/2_guest.png'); await G.evaluate("__sim.setSim(20)"); await G.click('#bStart'); await G.wait_for_timeout(200)
    ran=not await G.evaluate("document.getElementById('bStop').disabled"); await G.wait_for_function("document.getElementById('bStop').disabled",timeout=30000); await G.wait_for_timeout(200)
    ok('visitor runs it once and the cube ends at the same place',ran and (await G.evaluate("JSON.stringify(__sim.sceneState().cubes)"))==after)
    await G.click('#bStart'); await G.wait_for_timeout(500)
    ok('a second Start opens the sign-in screen',await gate(G) and 'Sign in or create' in await G.inner_text('#gErr')); await G.screenshot(path=OUT+'/3_signin.png')
    await G.click('#gBack'); await G.wait_for_timeout(500); ok('Back to the shared program works',not await gate(G) and (await X(G))==src)
    bad=[]
    for s in ['.blocklyToolboxDiv .blocklyTreeRow >> nth=2','#bNew','#bOpen','#bSave','#bSaveAs','#bShare','#bExit','#bBack','#bHome','#bAddCube','#bReset','#bCubesSave','#bConn','.dial .seg >> nth=0','.blocklyBlockCanvas .blocklyText >> nth=3','#guestGo']:
        await G.locator(s).click(force=True); await G.wait_for_timeout(350)
        if not await gate(G): bad.append(s); continue
        await G.click('#gBack'); await G.wait_for_timeout(450)
    ok('every edit control and every block leads to the sign-in screen',not bad and (await X(G))==src,bad)
    pt=await G.evaluate("__sim.cubeScreen(0)"); print('  cube',pt)
    x,y=(pt['x'],pt['y']) if isinstance(pt,dict) else pt; await G.mouse.click(x,y); await G.wait_for_timeout(400); ok('a cube cannot be moved: sign-in screen',await gate(G)); 
    if await gate(G): await G.click('#gBack'); await G.wait_for_timeout(400)
    await G.click('#bNight'); await G.click('#bZin'); await G.click('#bView'); ok('looking around stays free (Night, zoom, View)',not await gate(G)); await G.click('#bNight')
    await G.reload(); await G.wait_for_function('window.__sim'); await G.wait_for_timeout(600); await G.click('#bStart'); await G.wait_for_timeout(400); ok('reload does not give another run',await gate(G))
    await G.click('#gBtn'); await G.wait_for_selector('#gate.on',state='hidden'); await G.wait_for_timeout(1500)
    n=await G.evaluate("__sim.ws.getTopBlocks().length&&__sim.ws.getAllBlocks().every(b=>b.isShadow()||b.isMovable()&&b.isEditable())")
    ok('new account: the shared program opens in it, ready to edit, and is saved',(await X(G))==src and n and not await G.is_visible('#guestBar') and '#p=' not in G.url and 'dobot' in (await G.evaluate("__mockStore()"))['u2'].get('xml',''))
    await G.click('#bStart'); await G.wait_for_timeout(300); ok('signed in: Start works again',not await gate(G) and not await G.evaluate("document.getElementById('bStop').disabled"))
    # someone who already has a program is asked before it is replaced
    await A.click('#shClose'); await A.evaluate("__sim.loadXml(__sim.EX.square)"); await A.wait_for_timeout(1400); own=await X(A); H=A; await H.goto(url); await H.wait_for_timeout(1500)
    ok('signed-in user opening a link sees the shared program first',not await gate(H) and (await X(H))==src)
    await H.click('#guestGo'); await H.wait_for_selector('#dlg.on'); await H.click('#dr button:has-text("Keep mine")'); await H.wait_for_timeout(400); ok('Keep mine keeps their own program',(await X(H))==own)
    H2=H; await H2.goto(url); await H2.wait_for_timeout(1500); await H2.click('#guestGo'); await H2.wait_for_selector('#dlg.on'); await H2.click('#dr button:has-text("Open it")'); await H2.wait_for_timeout(500); ok('Open it opens the shared one',(await X(H2))==src)
    # damaged and hostile links
    c3=await ctxt('u3','Noa'); B=await page(c3,url[:-40]); ok('a cut link gives a clear message',await gate(B) and 'not complete' in await B.inner_text('#gErr'),await B.inner_text('#gErr'))
    for nm,xml in (('field','<xml><block type="dobot_get_current_coordinate"><field name="value">1);window.__pwn=1;(0</field></block></xml>'),('colour',"<xml><block type=\"colour_picker\"><field name=\"COLOUR\">'+(window.__pwn=1)+'</field></block></xml>"),('id','<xml><block type="dobot_home" id="x\');window.__pwn=1;(\'"></block></xml>')):
        e='0'+base64.urlsafe_b64encode(json.dumps({'n':'<img src=x onerror=window.__pwn=1>','t':'x','c':[],'x':xml}).encode()).decode().rstrip('=')
        c=await ctxt('u9','Eve'); Q=await page(c,U+'#p='+e)
        if not await gate(Q): await Q.click('#bStart'); await Q.wait_for_timeout(900)
        ok('hostile link ('+nm+') cannot run code',not await Q.evaluate("!!window.__pwn")); await c.close()
    r=await H2.evaluate("""(()=>{const bad=[];const d=Blockly.Xml.textToDom(__sim.TOOLBOX);for(const b of [...d.getElementsByTagName('block')])if(b.parentNode.tagName.toLowerCase()==='category'){try{__sim.loadXml('<xml>'+new XMLSerializer().serializeToString(b)+'</xml>');__sim.loadXml(__sim.xmlText())}catch(e){bad.push(b.getAttribute('type')+': '+e.message)}}
      for(const k in __sim.EX)try{__sim.loadXml(__sim.EX[k])}catch(e){bad.push(k+e.message)}return bad})()"""); ok('every toolbox block and example still loads and saves',not r,r)
    # phones and tablets
    for nm,w,h in (('phone',360,740),('phone landscape',844,390),('tablet',820,1180),('narrow',910,700),('tablet landscape',1000,640),('1210',1210,760)):
        c=await ctxt('u5','Gal',w,h,w<1000 and w!=910); P=await page(c,url)
        fit=await P.evaluate("(()=>{const r=i=>document.getElementById(i).getBoundingClientRect(),t=r('tb');return ['bShare','bExit','bStart'].every(i=>r(i).width>0&&r(i).right<=t.right+.5&&r(i).right<=innerWidth)&&r('guestGo').right<=innerWidth&&r('bEm').right<=innerWidth+1&&document.documentElement.scrollWidth<=innerWidth+1})()")
        await P.screenshot(path=f"{OUT}/4_{nm.replace(' ','_')}.png")
        if w<1000 and w!=910:
            await P.locator('.blocklyBlockCanvas .blocklyText',has_text='Home').first.tap(force=True)
        else: await P.click('#bNew',force=True)
        await P.wait_for_timeout(400); ok(f'{nm} {w}x{h}: fits, and an edit opens the sign-in screen',fit and await gate(P),(fit,await gate(P))); 
        v=await P.evaluate("(()=>{const r=document.getElementById('gBack').getBoundingClientRect();return r.width>0&&r.right<=innerWidth})()"); 
        if not v: ok(nm+': Back link visible',False)
        await c.close()
    ok('no JS errors',not errs,errs)
  finally: srv.terminate()
  print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
