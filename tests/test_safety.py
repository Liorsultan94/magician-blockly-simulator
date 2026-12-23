"""Shared programs cannot run code, the account cannot be overwritten by a failed read, My programs and earlier versions, files from the site itself."""
import asyncio, functools, http.server, json, pathlib, threading
from playwright.async_api import async_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent; res=[]
MOCK=(ROOT/'tests/mockfb.js').read_text()
def ok(n,c,i=''):
    res.append(bool(c));print('PASS' if c else 'FAIL',n,'' if c else str(i)[:700])
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Q,directory=str(ROOT))); threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_port}/index.html'
BAD="1');window.__mark=1;//"
async def main():
   async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    # ---- 1. hostile programs (the marker is harmless)
    pg=await br.new_page(viewport={'width':1300,'height':850}); pg.set_default_timeout(8000); errs=[];pg.on('pageerror',lambda e:errs.append(str(e))); outside=[]
    pg.on('request',lambda r:outside.append(r.url) if 'jsdelivr' in r.url else None); await pg.route('https://cdn.jsdelivr.net/**',lambda r:r.abort())
    await pg.route('**/firebase-config.js',lambda r:r.fulfill(body='window.FIREBASE_CONFIG=null;',content_type='text/javascript'))
    await pg.goto(URL); await pg.wait_for_function('window.__sim'); ok('three.js loads from the site itself: works when the public copy is blocked',await pg.evaluate('!!THREE.OrbitControls') and not outside,outside)
    await pg.evaluate("()=>{__sim.openApp();__sim.setSim(20)}")
    H='<block type="dobot_home"%s>%s</block>'
    bad={'title instead of field':f'<block type="dobot_pump"><title name="io">{BAD}</title></block>','field':f'<block type="dobot_pump"><field name="io">{BAD}</field></block>','upper-case FIELD':f'<block type="dobot_pump"><FIELD name="io">{BAD}</FIELD></block>',
      'comment with a line separator':H%('','<comment>a&#x2028;window.__mark=1&#x2028;b</comment>'),'comment with a carriage return':H%('','<comment>a&#13;window.__mark=1;//</comment>'),
      'comment that closes itself (function)':'<block type="procedures_defnoreturn"><field name="NAME">f</field><comment>x */ window.__mark=1; /*</comment></block><block type="procedures_callnoreturn"><mutation name="f"></mutation></block>',
      'block id with a quote':H%(' id="x\');window.__mark=1;//"',''),'block id with $\'':H%(' id="abc$"',''),'nested tag in a field':f'<block type="dobot_pump"><field name="io"><b>{BAD}</b></field></block>',
      'variable name':'<block type="variables_set"><field name="VAR">a=1;window.__mark=1;b</field></block>','unknown tag around a field':f'<block type="dobot_pump"><x><field name="io">{BAD}</field></x></block>','block type':'<block type="constructor"></block>'}
    out=await pg.evaluate("""async bad=>{const o={};for(const k in bad){window.__mark=0;let r='';try{__sim.loadXml('<xml>'+bad[k]+'</xml>');const c=__sim.buildJS();r=await __sim.run()}catch(e){r='refused'}o[k]=[window.__mark,r]}return o}""",bad)
    ok('12 hostile programs: none of them runs code',all(v[0]==0 for v in out.values()),out)
    ev=await pg.evaluate("""async BAD=>{const s=__sim,o={};window.__mark=0;s.loadXml('<xml><block type="dobot_pump" id="p1"><field name="io">1</field></block></xml>');const c0=s.xmlText();
      const evs=[{type:'create',blockId:'n1',ids:['n1'],xml:'<block type="dobot_pump" id="n1"><title name="io">'+BAD+'</title></block>'},{type:'create',blockId:"q');window.__mark=1;//",ids:[],xml:'<block type="dobot_home" id="q\\');window.__mark=1;//"></block>'},{type:'change',blockId:'p1',element:'field',name:'io',newValue:BAD},{type:'change',blockId:'p1',element:'nothing',newValue:'1'},{type:'zzz',blockId:'p1'}];
      evs.forEach(s.applyBlockEv);o.same=s.xmlText()===c0;s.applyBlockEv({type:'change',blockId:'p1',element:'comment',newValue:'a\\u2028window.__mark=1\\u2028b'});await s.run();
      s.applyBlockEv({type:'change',blockId:'p1',element:'field',name:'io',newValue:'0'});s.applyBlockEv({type:'create',blockId:'n2',ids:['n2'],xml:'<block type="dobot_home" id="n2" x="10" y="90"></block>'});o.good=s.ws.getBlockById('p1').getFieldValue('io')==='0'&&!!s.ws.getBlockById('n2');o.mark=window.__mark;return o}""",BAD)
    ok('changes from a shared room: hostile ones are dropped, normal ones work',ev=={'same':True,'good':True,'mark':0},ev)
    keep=await pg.evaluate("""()=>{const x='<xml xmlns="http://www.w3.org/1999/xhtml"><block type="text_print" id="a1" x="5" y="6"><comment pinned="false" h="80" w="160">my note\\nline 2</comment><value name="TEXT"><shadow type="text" id="a2"><field name="TEXT">שלום "x" &lt;b&gt;</field></shadow></value></block></xml>';__sim.loadXml(x);return[__sim.xmlText()===x,__sim.xmlText()]}""")
    ok('an ordinary program with a comment and Hebrew text is unchanged',keep[0],keep[1])
    # ---- replacing a program asks first
    await pg.evaluate("()=>{__sim.loadXml(__sim.EX.stack);__sim.ws.getTopBlocks()[0].moveBy(7,7)}"); x=await pg.evaluate("__sim.xmlText()"); await pg.select_option('#ex','square'); await pg.wait_for_selector('#dlg.on'); await pg.click('#dr button:has-text("Cancel")')
    ok('Examples asks before it replaces the program; Cancel keeps it',await pg.evaluate("__sim.xmlText()")==x); await pg.select_option('#ex','square'); await pg.click('#dr .pr'); await pg.wait_for_timeout(150); await pg.select_option('#ex','pick'); await pg.wait_for_timeout(150)
    ok('an unchanged example is replaced without a question',not await pg.is_visible('#dlg.on') and 'pick' in await pg.inner_text('#fname'))
    ok('no JS errors',not errs,errs)
    # ---- start-up failure
    p2=await br.new_page(); await p2.route('**/three*.js',lambda r:r.abort()); await p2.route('**/cdn.jsdelivr.net/**',lambda r:r.abort()); await p2.goto(URL); await p2.wait_for_timeout(500); ok('if the 3D files cannot load at all, the page says so',await p2.is_visible('#fatal') and 'did not load' in await p2.inner_text('#fatal')); await p2.close()
    p2=await br.new_page(); await p2.route('**/three/*.js',lambda r:r.abort()); await p2.route('https://cdn.jsdelivr.net/**',lambda r:asyncio.ensure_future(r.fulfill(path=str(ROOT/'three'/r.request.url.rsplit('/',1)[1])))); await p2.goto(URL); await p2.wait_for_function('window.__sim'); ok('if the site copy of the 3D files is missing, the public copy is used',True); await p2.close()
    # ---- account
    ctx=await br.new_context(viewport={'width':1400,'height':860}); ctx.set_default_timeout(8000); await ctx.add_init_script(MOCK); a=await ctx.new_page(); aerr=[];a.on('pageerror',lambda e:aerr.append(str(e))); E=a.evaluate; saved=lambda:E("__mockStore().u1")
    await a.goto(URL); await a.wait_for_function('window.__sim'); await a.click('#gBtn'); await a.wait_for_selector('#gate.on',state='hidden'); await a.click('#apps .app[data-a=Blockly]')
    await E("()=>{__sim.loadXml(__sim.EX.stack)}"); await a.wait_for_timeout(1500); mine=(await saved())['xml']
    await E("localStorage.setItem('mock.failget','1')"); await a.reload(); await a.wait_for_function('window.__sim'); await a.wait_for_selector('#dlg.on',timeout=9000); msg=await a.inner_text('#dp'); await a.click('#dr button:has-text("Close")')
    await a.click('#apps .app[data-a=Blockly]'); await E("()=>{__sim.loadXml(__sim.EX.square)}"); await a.wait_for_timeout(1500)
    ok('the account cannot be read: the saved program is not overwritten, and the page says it is not saving',(await saved())['xml']==mine and 'could not be read' in msg and await a.is_visible('#cloudWarn'),msg)
    await E("document.getElementById('bCubesSave').click()"); early=(await saved()).get('cubeSet')
    here=await E("__sim.xmlText()"); await E("localStorage.removeItem('mock.failget')"); await a.click('#cloudWarn'); await a.wait_for_selector('#dlg.on'); await a.click('#dr .pr'); await a.wait_for_timeout(1500); s=await saved()
    ok('cubes saved while the account could not be read are written once it is back',early is None and len(s['cubeSet']['cubes'])>0,(early,s.get('cubeSet')))
    ok('when it can be read again: the saved program comes back and the new work is kept as an earlier version',await E("__sim.xmlText()")==mine and s['xml']==mine and any(v['xml']==here for v in s['versions']) and not await a.is_visible('#cloudWarn'),s.get('versions'))
    # My programs
    await a.click('#bProgs'); await a.click('#pgSave'); await a.fill('#dinput','tower'); await a.click('#dr .pr'); await a.wait_for_timeout(300); await a.click('#pgClose')
    await a.click('#bNew'); await a.click('#dr .pr'); await E("()=>{__sim.loadXml(__sim.EX.pick)}"); await a.wait_for_timeout(1300); await a.click('#bProgs'); await a.click('#pgSave'); await a.fill('#dinput','moving'); await a.click('#dr .pr'); await a.wait_for_timeout(300)
    names=await a.locator('#pgList li b').all_inner_texts(); await a.screenshot(path='/tmp/progs.png'); ok('two named programs in one account',names==['moving','tower'],names)
    await a.locator('#pgList li:has-text("tower") button:has-text("Open")').click(); await a.wait_for_timeout(300); ok('opening one brings it back',await E("__sim.xmlText()")==mine and 'tower' in await a.inner_text('#fname'))
    await a.reload(); await a.wait_for_function('window.__sim'); await a.wait_for_selector('#gate.on',state='hidden'); await a.wait_for_timeout(300); await a.click('#apps .app[data-a=Blockly]'); await a.click('#bProgs'); n=await a.locator('#pgList li').count(); nv=await a.locator('#pgVers li button').count()
    ok('the lists are still there after a reload',n==2 and nv>=2,(n,nv)); await a.locator('#pgList li:has-text("moving") .rm').click(); await a.click('#dr .pr'); await a.wait_for_timeout(300); ok('Delete removes only that program',await a.locator('#pgList li b').all_inner_texts()==['tower']); await a.click('#pgClose')
    # a program that cannot be opened is kept
    await E("()=>{const f=JSON.parse(localStorage['mock.fs']);f['users/u1'].xml='<xml><block type=\"new_block_type\"></block></xml>';window.__f=JSON.stringify(f)}"); await a.wait_for_timeout(1200); await E("()=>{const f=JSON.parse(localStorage['mock.fs']);f['users/u1'].xml='<xml><block type=\"new_block_type\"></block></xml>';localStorage['mock.fs']=JSON.stringify(f)}"); await a.reload(); await a.wait_for_function('window.__sim'); await a.wait_for_selector('#gate.on',state='hidden'); await a.wait_for_timeout(1500)
    ok('a saved program that cannot be opened is kept as an earlier version',any('new_block_type' in v['xml'] for v in (await saved())['versions']))
    # nobody can pull a user into a room
    await E("()=>{const f=JSON.parse(localStorage['mock.fs']),t=Date.now();f['rooms/evil']={owner:'x9',members:['x9'],invited:['u1'],roles:{},names:{x9:'X'},photos:{},xml:'<xml></xml>',by:'x9',at:t,closed:false};f['inbox/u1/items/x9']={from:'x9',name:'X',last:'accepted',at:t,unread:true,type:'accepted',room:'evil'};localStorage['mock.fs']=JSON.stringify(f);window.dispatchEvent(new StorageEvent('storage',{key:'mock.fs'}))}"); await a.wait_for_timeout(900)
    ok('an "accepted" that nobody asked for does not open a room',await E("__sim.roomInfo()") is None)
    ok('no JS errors in the account',not aerr,aerr); await br.close()
   print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
