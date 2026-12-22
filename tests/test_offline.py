import asyncio, pathlib, base64, io, zipfile, subprocess, shutil, time
from playwright.async_api import async_playwright
PK='/tmp/pk'; res=[]
def ok(n,c,i=''):
    res.append(c);print('PASS' if c else 'FAIL',n,'' if c else str(i)[:600])
STUB="""window.claude={use:async n=>n==='downloads'?{save:async({filename,data})=>{const b=new Uint8Array(await data.arrayBuffer());let s='';for(let i=0;i<b.length;i+=32768)s+=String.fromCharCode.apply(null,b.subarray(i,i+32768));window.__saved={filename,b64:btoa(s)};return{status:'saved'}}}:null}"""
async def main():
  srv=subprocess.Popen(['python3','-m','http.server','8765','--bind','127.0.0.1'],cwd='/home/claude/sim',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
  try:
   async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--allow-file-access-from-files'])
    async def route(r):
        u=r.request.url;f=PK+'/three/package/'+u.split('three@0.147.0/',1)[1]
        await r.fulfill(path=f,headers={'access-control-allow-origin':'*'})
    # 1) hosted page (like the artifact): Offline button builds the package
    pg=await br.new_page(viewport={'width':1500,'height':900}); await pg.route('https://cdn.jsdelivr.net/**',route)
    await pg.add_init_script(STUB); errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto('http://127.0.0.1:8765/index.html'); await pg.wait_for_function('window.__sim'); await pg.wait_for_timeout(500); await pg.evaluate("__sim.openApp()")
    ok('hosted page: Offline button shown',await pg.is_visible('#bOff'))
    await pg.evaluate("window.showSaveFilePicker=async o=>({name:o.suggestedName,createWritable:async()=>({write:async d=>{window.__w=d},close:async()=>{}})});0")
    await pg.evaluate("__sim.ws.clear()"); await pg.click('#bNew'); await pg.click('#bSaveAs'); await pg.wait_for_timeout(300)
    ok('hosted page: where the browser allows it, SaveAs writes a .blockly directly',(await pg.evaluate('typeof window.__w'))=='string' and (await pg.evaluate('window.__saved')) is None)
    await pg.evaluate('window.__saved=null')
    await pg.evaluate("__sim.ws.clear()"); await pg.click('#bNew'); await pg.wait_for_timeout(200)
    await pg.evaluate("window.__pk=0;window.showSaveFilePicker=async()=>{window.__pk++;throw Object.assign(new Error('blocked'),{name:'SecurityError'})};0")
    await pg.click('#bSave'); await pg.wait_for_timeout(300)
    if await pg.is_visible('#dlg.on'): await pg.click('#dr .pr')
    await pg.wait_for_function('window.__saved',timeout=5000)
    sv0=await pg.evaluate('window.__saved'); await pg.evaluate('window.__saved=null')
    ok('hosted page: when the browser blocks the Save As window, Save falls back to a zip',await pg.evaluate('window.__pk')==1 and sv0['filename'].endswith('.zip'),sv0 and sv0['filename'])
    await pg.click('#bOff'); await pg.wait_for_function('window.__saved',timeout=20000)
    sv=await pg.evaluate('window.__saved'); z=zipfile.ZipFile(io.BytesIO(base64.b64decode(sv['b64'])))
    names=z.namelist(); ok('package is a valid zip named Magician Blockly Simulator.zip',sv['filename']=='Magician Blockly Simulator.zip' and z.testzip() is None,names)
    out=pathlib.Path('/tmp/offline'); shutil.rmtree(out,ignore_errors=True); z.extractall(out); d=out/'Magician Blockly Simulator'
    html=(d/'index.html').read_text()
    ok('package has index.html, Blockly, media, three.js and README; no internet links',all((d/f).exists() for f in ['index.html','README.txt','blockly/blockly_compressed.js','blockly/en.js','media/sprites.png','media/logo.png','three/three.min.js','three/OrbitControls.js']) and 'src="https:' not in html,names)
    # 2) offline copy opened from the computer, no internet at all
    op=await br.new_page(viewport={'width':1500,'height':900}); oerr=[];op.on('pageerror',lambda e:oerr.append(str(e)))
    reqs=[];op.on('request',lambda r:reqs.append(r.url) if not r.url.startswith(('file:','data:','blob:')) else None)
    await op.goto('file://'+str(d/'index.html').replace(' ','%20')); await op.wait_for_function('window.__sim',timeout=15000); await op.wait_for_timeout(500); await op.evaluate("__sim.openApp()")
    ok('offline copy runs with no internet and no errors, 3D view works',not oerr and not reqs and await op.evaluate('!!window.THREE&&__sim.OFFLINE'),(oerr,reqs))
    ok('offline copy hides the Offline button',not await op.is_visible('#bOff'))
    opts=await op.evaluate("""(async()=>{let got=null;window.showSaveFilePicker=async o=>{got=o;throw Object.assign(new Error('x'),{name:'AbortError'})};document.getElementById('bNew').click();await new Promise(r=>setTimeout(r,300));const b=document.querySelector('#dr .pr');if(b)b.click();await new Promise(r=>setTimeout(r,200));document.getElementById('bSave').click();await new Promise(r=>setTimeout(r,200));return {got,fname:document.getElementById('fname').textContent}})()""")
    exp='project_'+time.strftime('%m%d')
    ok('Save opens a Save As window: '+exp+'.blockly, type *.blockly, in Documents',opts['got'] and opts['got']['suggestedName']==exp+'.blockly' and opts['got']['types'][0]['description']=='*.blockly' and opts['got']['startIn']=='documents' and opts['fname'].endswith(exp+'.blockly'),opts)
    await op.evaluate("__sim.loadXml(__sim.EX.pick)"); x=await op.evaluate("__sim.xmlText()")
    await op.evaluate("delete window.showSaveFilePicker")
    async with op.expect_download() as di:
        await op.click('#bSaveAs'); await op.fill('#dinput','my program'); await op.click('#dr .pr')
    dw=await di.value; path=await dw.path(); body=pathlib.Path(path).read_text()
    ok('offline Save writes a real "my program.blockly" file with the program XML',dw.suggested_filename=='my program.blockly' and body==x,(dw.suggested_filename,body[:80]))
    # opens in DobotStudio's own Blockly page
    ref=await br.new_page(); await ref.goto('file:///tmp/ds/dobots/index.html?lang=en'); await ref.wait_for_timeout(1200)
    n=await ref.evaluate("t=>{Code.workspace.clear();Blockly.Xml.domToWorkspace(Blockly.Xml.textToDom(t),Code.workspace);return Code.workspace.getAllBlocks().length}",body)
    ok('the saved .blockly opens in DobotStudio\'s Blockly (%d blocks)'%n,n==await op.evaluate("__sim.ws.getAllBlocks().length"))
    # open it back in the offline copy
    await op.evaluate("__sim.ws.clear()")
    await op.set_input_files('input[type=file]',path); await op.wait_for_timeout(300)
    ok('Open reads the .blockly back',await op.evaluate("__sim.xmlText()")==x)
    # 3) a normal website (e.g. GitHub Pages): no claude.ai around it
    gp=await br.new_page(viewport={'width':1500,'height':900}); await gp.route('https://cdn.jsdelivr.net/**',route); gerr=[];gp.on('pageerror',lambda e:gerr.append(str(e)))
    await gp.route('**/firebase-config.js',lambda r: r.fulfill(body='window.FIREBASE_CONFIG=null;',content_type='text/javascript'))# this part is about saving, so without the sign-in screen
    await gp.goto('http://127.0.0.1:8765/index.html'); await gp.wait_for_function('window.__sim'); await gp.wait_for_timeout(800); await gp.evaluate("__sim.openApp()")
    ok('website: Offline button hidden',not await gp.is_visible('#bOff'))
    await gp.evaluate("delete window.showSaveFilePicker;window.showSaveFilePicker=undefined;0")
    async with gp.expect_download() as di:
        await gp.click('#bSaveAs'); await gp.fill('#dinput','web test'); await gp.click('#dr .pr')
    dw=await di.value
    ok('website without a Save As window: downloads web test.blockly (not zip)',dw.suggested_filename=='web test.blockly' and pathlib.Path(await dw.path()).read_text()==await gp.evaluate("__sim.xmlText()"),dw.suggested_filename)
    ok('website: no JS errors',not gerr,gerr)
    ok('no JS errors on hosted page',not errs,errs)
    await br.close()
  finally: srv.terminate()
  print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
