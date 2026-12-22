import asyncio, sys, pathlib, base64, io, zipfile, math, json
from playwright.async_api import async_playwright
PK='/tmp/pk'
res=[]
def ok(name,cond,info=''):
    res.append((name,bool(cond)));print(('PASS' if cond else 'FAIL'),name,'' if cond else str(info)[:900])
N='<shadow type="math_number"><field name="NUM">%s</field></shadow>'
async def main():
  async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--allow-file-access-from-files'])
    # ---------- DobotStudio's own Blockly page (reference) ----------
    ref=await br.new_page(viewport={'width':1300,'height':800})
    ref.on('dialog',lambda d: asyncio.ensure_future(d.dismiss()))
    await ref.goto('file:///tmp/ds/dobots/index.html?lang=en'); await ref.wait_for_timeout(1200)
    await ref.evaluate("Code.updateFromHWVersion()"); await ref.wait_for_timeout(300)
    # ---------- simulator ----------
    pg=await br.new_page(viewport={'width':1500,'height':900})
    errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    async def route(r):
        u=r.request.url
        if 'three@0.147.0/' in u:
            f=PK+'/three/package/'+u.split('three@0.147.0/',1)[1]
            if pathlib.Path(f).exists(): return await r.fulfill(path=f)
        await r.abort()
    await pg.route('https://cdn.jsdelivr.net/**',route)
    await pg.goto('file:///home/claude/sim/index.html')
    await pg.wait_for_function('window.__sim',timeout=15000)
    ok('starts on the Applications screen with the Blockly, Lobby and Study tiles',await pg.is_visible('#home.on') and (await pg.locator('#apps .app .t').all_inner_texts())==['Blockly','Lobby','Study'] and 'Blockly' in await pg.inner_text('#apps') and 'Lobby' in await pg.inner_text('#apps'))
    await pg.hover('#apps .app[data-a=Lobby]'); await pg.wait_for_timeout(250); await pg.screenshot(path='/home/claude/tests/v19_apps.png',clip={'x':0,'y':130,'width':720,'height':400})
    await pg.mouse.move(1200,700); await pg.wait_for_timeout(200); await pg.screenshot(path='/home/claude/tests/v19_apps2.png',clip={'x':0,'y':130,'width':720,'height':400})
    await pg.click('#apps .app[data-a=Blockly]'); await pg.wait_for_timeout(200)
    ok('clicking Blockly opens the simulator; Exit goes back to Applications',not await pg.is_visible('#home.on'))
    await pg.click('#bExit'); await pg.wait_for_timeout(100); hv=await pg.is_visible('#home.on'); await pg.click('#apps .app[data-a=Blockly]'); await pg.wait_for_timeout(150)
    ok('Exit shows the Applications screen again',hv and not await pg.is_visible('#home.on'))
    ok('simulator loads without JS errors',not errs,errs)
    E=pg.evaluate
    # ---------- 1. toolbox identical to DobotStudio (Magician) ----------
    walk="""(t)=>{const w=(n,d)=>{let s='';for(const c of n.children){const tg=c.tagName.toLowerCase();if(tg=='category')s+='  '.repeat(d)+'['+c.getAttribute('name')+'|'+c.getAttribute('colour')+'|'+(c.getAttribute('custom')||'')+']\\n'+w(c,d+1);else if(tg=='block')s+='  '.repeat(d)+c.getAttribute('type')+'\\n';else s+='  '.repeat(d)+'sep\\n'}return s};return w(t,0)}"""
    tref=await ref.evaluate(f"({walk})(Code.workspace.options.languageTree)")
    tsim=await E(f"({walk})(__sim.ws.options.languageTree)")
    ok('toolbox: same categories, order, colours and blocks as DobotStudio',tref==tsim,'\n'.join(l for l in __import__('difflib').unified_diff(tref.splitlines(),tsim.splitlines(),lineterm='')))
    # toolbox flyout contents (with default shadows) identical
    fly="""(()=>{const out={};const t=Blockly.getMainWorkspace().options.languageTree;const w=n=>{for(const c of n.children){if(c.tagName.toLowerCase()=='category'){const bl=[...c.children].filter(x=>x.tagName.toLowerCase()=='block').map(x=>x.outerHTML.replace(/\\s+id="[^"]*"/g,'').replace(/>\\s+</g,'><').replace(/\\s+/g,' '));if(bl.length)out[c.getAttribute('name')]=bl;w(c)}}};w(t);return out})()"""
    fr=await ref.evaluate(fly); fs=await E(fly)
    import re
    nz=lambda x:re.sub(r'</field>s ','</field>',re.sub(r'<([a-z_]+)([^<>]*?)/>',r'<\1\2></\1>',x.replace(' xmlns="http://www.w3.org/1999/xhtml"','')))
    bad=[k for k in fr if [nz(x) for x in fr[k]]!=[nz(x) for x in fs.get(k,[])]]
    ok('toolbox blocks carry the same default values as DobotStudio',not bad,[ (k,fr[k][:2],fs.get(k,[])[:2]) for k in bad][:2])
    # ---------- 2. every block: same inputs, fields, labels, dropdown options ----------
    shape="""(types)=>{const w=new Blockly.Workspace();const o={};for(const t of types){try{const b=w.newBlock(t);o[t]={inline:b.getInputsInline(),out:!!b.outputConnection,prev:!!b.previousConnection,next:!!b.nextConnection,colour:b.getColour(),inputs:b.inputList.map(i=>({n:i.name,t:i.type,check:i.connection&&i.connection.check_,f:i.fieldRow.map(f=>({n:f.name||'',txt:f.getText(),opts:f.getOptions?f.getOptions().map(x=>x.join('=')):null}))}))}}catch(e){o[t]='ERR '+e.message}}w.dispose();return o}"""
    types=await ref.evaluate("Object.keys(Blockly.Blocks).filter(t=>t.startsWith('dobot_'))")
    sr=await ref.evaluate(f"({shape})({json.dumps(types)})"); ss=await E(f"({shape})({json.dumps(types)})")
    diff=[t for t in types if json.dumps(sr[t],sort_keys=True)!=json.dumps(ss.get(t),sort_keys=True)]
    ok(f'all {len(types)} Dobot block types match DobotStudio (labels, fields, dropdowns, inputs, colour)',not diff,[(t,sr[t],ss.get(t)) for t in diff[:2]])
    # ---------- 3. files: same XML format and same General Code ----------
    sample=open('/mnt/user-data/uploads/DobotStudio/config/bystore/Example.blockly').read()
    progs={'Example.blockly':sample}
    for k in ['pick','stack','square','dsx']: progs['EX.'+k]=await E(f"__sim.EX.{k}")
    # a program with every toolbox block, built in DobotStudio's own page
    allx=await ref.evaluate("""(()=>{const t=Code.workspace.options.languageTree;const ws=Code.workspace;ws.clear();let y=10;
      const w=n=>{for(const c of n.children){if(c.tagName.toLowerCase()=='category')w(c);else if(c.tagName.toLowerCase()=='block'){const b=Blockly.Xml.domToBlock(c,ws);b.moveBy(10,y);y+=60}}};w(t);
      return Blockly.Xml.domToText(Blockly.Xml.workspaceToDom(ws))})()""")
    progs['every toolbox block (made in DobotStudio)']=allx
    # changed dropdowns and values, made in DobotStudio
    mixed=await ref.evaluate("""(()=>{const ws=Code.workspace;ws.clear();const mk=(t,f)=>{const b=ws.newBlock(t);b.initSvg();b.render();for(const k in f)b.setFieldValue(f[k],k);return b};
      mk('dobot_gripper',{io:'2'});mk('dobot_selectendtype',{type:'59.701'});const m=mk('dobot_setiomultiplexing',{value:'7'});m.setFieldValue('8','io');mk('dobot_set_output',{io:'18',value:'1'});
      mk('dobot_SetInfraredSensor',{io:'1',version:'1',port:'3'});mk('dobot_get_joint_angle',{value:'0'});mk('dobot_linearRail',{enable:'1',version:'1'});mk('dobot_pump',{io:'0'});
      return Blockly.Xml.domToText(Blockly.Xml.workspaceToDom(ws))})()""")
    progs['changed dropdowns (made in DobotStudio)']=mixed
    for name,x in progs.items():
        # load in DobotStudio page
        r1=await ref.evaluate("""(x)=>{try{Code.workspace.clear();Blockly.Xml.domToWorkspace(Blockly.Xml.textToDom(x),Code.workspace);
            return {py:Blockly.Python.workspaceToCode(Code.workspace),xml:Blockly.Xml.domToText(Blockly.Xml.workspaceToDom(Code.workspace)),n:Code.workspace.getAllBlocks().length}}catch(e){return {err:String(e)}}}""",x)
        r2=await E("""(x)=>{try{__sim.loadXml(x);return {py:__sim.pyText(),xml:__sim.xmlText(),n:__sim.ws.getAllBlocks().length}}catch(e){return {err:String(e)}}}""",x)
        okk='err' not in r1 and 'err' not in r2 and r1['py']==r2['py'] and r1['n']==r2['n']
        ok(f'{name}: opens in both, same block count, same General Code',okk,(r1.get('err'),r2.get('err'),r1.get('py','')[:400],'---',r2.get('py','')[:400]))
        # what the simulator saves must open in DobotStudio and give the same code
        r3=await ref.evaluate("""(x)=>{try{Code.workspace.clear();Blockly.Xml.domToWorkspace(Blockly.Xml.textToDom(x),Code.workspace);return {py:Blockly.Python.workspaceToCode(Code.workspace),n:Code.workspace.getAllBlocks().length}}catch(e){return {err:String(e)}}}""",r2.get('xml',''))
        ok(f'{name}: file saved by the simulator opens in DobotStudio unchanged',('err' not in r3) and r3.get('py')==r1.get('py') and r3.get('n')==r1.get('n'),r3)
    # ---------- 4. kinematics & physics ----------
    home=await E("__sim.fk({j1:0,j2:45,j3:45,j4:0})")
    ok('Home pose (Joint2=Joint3=45) = (259.1, 0, -8.5)',abs(home['x']-259.104)<0.01 and abs(home['z']+8.485)<0.01,home)
    rt=await E("""(()=>{let m=0;for(const p of [[200,0,50],[200,-60,-35],[260,0,-35],[280,50,30],[220,100,0],[150,-150,20]]){const q={x:p[0],y:p[1],z:p[2],r:10};const f=__sim.fk(__sim.ik(q));m=Math.max(m,Math.hypot(f.x-q.x,f.y-q.y,f.z-q.z),Math.abs(f.r-10))}return m})()""")
    ok('IK/FK round trip < 1e-6 mm',rt<1e-6,rt)
    g=await E("""(()=>{let m=0,m2=0;for(const j of [{j1:0,j2:45,j3:45,j4:0},{j1:40,j2:10,j3:70,j4:-20},{j1:-75,j2:80,j3:5,j4:30}]){__sim.setJ(j);const q=__sim.phys(j),w=__sim.W(q.x,q.y,q.z),g=__sim.gfx();m=Math.max(m,Math.hypot(g.tip[0]-w.x,g.tip[1]-w.y,g.tip[2]-w.z));m2=Math.max(m2,Math.hypot(g.wrist[0]-g.foreEnd[0],g.wrist[1]-g.foreEnd[1],g.wrist[2]-g.foreEnd[2]))}return [m,m2]})()""")
    ok('3D drawing matches the kinematics exactly (tool tip, forearm end)',g[0]<1e-3 and g[1]<1e-3,g)
    # trapezoidal timing: 100 mm MoveTo at 200 mm/s * 50% = 100 mm/s, 100 mm/s2: triangle-free -> T = d/v + v/a = 1 + 1 = 2 s
    await pg.click('#bReset')
    t=await E("""(async()=>{__sim.setSim(1);__sim.loadXml('<xml><block type="dobot_goto"><value name="xBias">%s</value><value name="yBias">%s</value><value name="zBias">%s</value></block></xml>');__sim.S.accRatio=50;const t0=performance.now();await __sim.run();return (performance.now()-t0)/1000})()"""%(N%259.119,N%100,N%-8.485))
    ok('MoveTo 100 mm at 100 mm/s, 100 mm/s² takes 2.0 s (trapezoid profile)',abs(t-2.0)<0.15,t)
    await E("__sim.setSim(8)")
    async def runx(x,reset=True):
        await E("x=>__sim.loadXml(x)",x)
        if reset: await pg.click('#bReset')
        return await E("__sim.run()")
    def chain(*bl):
        out=''
        for b_ in reversed(bl): out=b_[:-8]+('<next>%s</next>'%out if out else '')+'</block>'
        return '<xml>'+out+'</xml>'
    def mv(t,x,y,z): return f'<block type="{t}"><value name="xBias">{N%x}</value><value name="yBias">{N%y}</value><value name="zBias">{N%z}</value></block>'
    await runx(chain(mv('dobot_goto',200,-100,30),mv('dobot_goto',280,80,-20)))
    tr=await E("__sim.trace()"); pts=[tr[i:i+3] for i in range(0,len(tr),3)]
    a=(200,90,100);c=(280,40,-80)
    def dev(pt):
        ax=[c[i]-a[i] for i in range(3)];L=math.sqrt(sum(v*v for v in ax));tt=sum((pt[i]-a[i])*ax[i] for i in range(3))/L/L
        return math.sqrt(sum((pt[i]-(a[i]+ax[i]*tt))**2 for i in range(3))) if -1e-4<=tt<=1+1e-4 else 9e9
    k=min(range(len(pts)),key=lambda i:math.dist(pts[i],a))
    ok('MoveTo is a straight line (deviation < 0.001 mm)',max(dev(q) for q in pts[k:])<1e-3 and math.dist(pts[-1],c)<1e-3)
    await runx(chain(mv('dobot_goto',200,-60,0),'<block type="dobot_setr"><value name="R">%s</value></block>'%(N%25),mv('dobot_jumpto',240,80,-20)))
    tr=await E("__sim.trace()"); pts=[tr[i:i+3] for i in range(0,len(tr),3)]
    up=[q for q in pts if abs(q[0]-200)<1e-3 and abs(q[2]-60)<1e-3]; dn=[q for q in pts if abs(q[0]-240)<1e-3 and abs(q[2]+80)<1e-3]; top=max(q[1] for q in pts)
    ok('JumpTo: straight up, level at +20 mm, straight down; R goes to 0',len(up)>=3 and len(dn)>=3 and abs(top-80)<1e-3 and abs(await E("__sim.api.pose(4)"))<1e-6,(len(up),len(dn),top))
    async def ex(name):
        await E(f"__sim.loadXml(__sim.EX.{name})"); await pg.click('#bReset'); return await E("__sim.run()")
    r=await ex('pick'); cb=await E("__sim.cubes()")
    ok('Pick & Place runs; cube lands on the table at (260,0)',r is True and abs(cb[0]['x']-260)<1e-6 and abs(cb[0]['z']+60)<1e-6,cb[0])
    r=await ex('stack'); cb=await E("__sim.cubes()")
    ok('Stack runs; 3 cubes stacked, bottoms -60/-35/-10',r is True and sorted(round(q['z']) for q in cb)==[-60,-35,-10],(r,cb,await pg.inner_text('#alarm')))
    ok('Square runs',await ex('square') is True)
    ok('DobotStudio Example.blockly runs',await ex('dsx') is True,await pg.inner_text('#alarm'))
    # drop from height falls to the table under gravity
    r=await runx(chain(mv('dobot_jumpto',200,0,-35),'<block type="dobot_pump"><field name="io">1</field></block>',mv('dobot_goto',230,0,40),'<block type="dobot_pump"><field name="io">0</field></block>'))
    cb=await E("__sim.cubes()")
    ok('cube released 75 mm above the table falls onto it',r is True and abs(cb[1]['z']+60)<1e-6 and abs(cb[1]['x']-230)<1e-6,cb[1])
    r=await runx(chain(mv('dobot_goto',200,30,-90)))
    ok('alarm: below the table',r is False and 'table' in await pg.inner_text('#alarm'))
    r=await runx(chain(mv('dobot_jumpto',500,0,0)))
    ok('alarm: out of workspace',r is False and 'workspace' in await pg.inner_text('#alarm'))
    r=await runx(chain(mv('dobot_goto',200,0,-50)))
    ok('alarm: collision with a cube',r is False and 'Collision' in await pg.inner_text('#alarm'))
    r=await runx('<xml><block type="dobot_setjointangle"><value name="Joint1">%s</value><value name="Joint2">%s</value><value name="Joint3">%s</value></block></xml>'%(N%120,N%45,N%45))
    ok('alarm: joint limit',r is False and 'Limit' in await pg.inner_text('#alarm'))
    # every toolbox block runs in the simulator
    await pg.click('#bReset')
    r=await E("""(async()=>{const s=__sim;const ws=s.ws;ws.clear();const t=ws.options.languageTree;let prev=null;const w=n=>{for(const c of n.children){if(c.tagName.toLowerCase()=='category'&&c.getAttribute('name')!=='Colour'&&c.getAttribute('name')!=='Lists'&&c.getAttribute('name')!=='Text'&&c.getAttribute('name')!=='Logic'&&c.getAttribute('name')!=='Loops'&&c.getAttribute('name')!=='Math')w(c);else if(c.tagName.toLowerCase()=='block'){const b=Blockly.Xml.domToBlock(c,ws);if(b.previousConnection&&b.type!=='dobot_jumpto'&&b.type!=='dobot_goto'){if(prev)prev.nextConnection.connect(b.previousConnection);prev=b}}}};w(t);return await s.run()})()""")
    ok('every DobotAPI statement block runs in the simulator',r is True,await pg.inner_text('#alarm'))
    # print / text, loops, variables, functions
    xml='''<xml><block type="procedures_defnoreturn" x="300" y="10"><mutation><arg name="h"></arg></mutation><field name="NAME">lift</field><statement name="STACK"><block type="dobot_move"><value name="xBias">%s</value><value name="yBias">%s</value><value name="zBias">%s<block type="variables_get"><field name="VAR">h</field></block></value></block></statement></block>
    <block type="controls_for" x="10" y="10"><field name="VAR">i</field><value name="FROM">%s</value><value name="TO">%s</value><value name="BY">%s</value><statement name="DO"><block type="procedures_callnoreturn"><mutation name="lift"><arg name="h"></arg></mutation><value name="ARG0"><block type="math_number"><field name="NUM">10</field></block></value></block></statement>
    <next><block type="text_print"><value name="TEXT"><block type="dobot_get_current_coordinate"><field name="value">3</field></block></value></block></next></block></xml>'''%(N%0,N%0,N%0,N%1,N%2,N%1)
    await pg.click('#bReset'); lg0=await pg.inner_text('#log')
    r=await runx(xml,False); lg=await pg.inner_text('#log')
    ok('loop + function + print to Running Log',r is True and '11.5147' in lg[len(lg0):],(r,lg[-300:]))
    # stop and jog
    await E("__sim.setSim(1)"); await E("__sim.loadXml(__sim.EX.stack)"); await pg.click('#bReset')
    await E("()=>{window.__p=__sim.run()}"); await pg.wait_for_timeout(700)
    en=await pg.is_enabled('#bStop'); await pg.click('#bStop'); r=await E("window.__p")
    ok('Stop halts a running program',en and r is False)
    await E("__sim.setSim(8)"); await pg.click('#bReset'); x0=await E("__sim.api.pose(1)")
    btn=pg.locator('.dial[data-l=X] .seg[data-k=X][data-s="1"]'); bb=await btn.bounding_box()
    await pg.mouse.move(bb['x']+bb['width']/2,bb['y']+bb['height']/2); await pg.mouse.down(); await pg.wait_for_timeout(80); await pg.mouse.up(); await pg.wait_for_timeout(150)
    xc=await E("__sim.api.pose(1)")
    ok('one click on X+ moves exactly 1 mm',abs(xc-x0-1)<1e-6,(x0,xc))
    await pg.mouse.down(); await pg.wait_for_timeout(1400); await pg.mouse.up(); await pg.wait_for_timeout(150)
    x1=await E("__sim.api.pose(1)")
    ok('jogging with the dials draws no yellow trace line',len(await E("__sim.trace()"))==0)
    ok('holding X+ moves slowly: about 10 mm/s at Speed 50 (%.1f mm in 1.4 s)'%(x1-xc),6<x1-xc<15,(xc,x1))
    await pg.screenshot(path='/home/claude/tests/v5_panel.png',clip={'x':1080,'y':130,'width':420,'height':770})
    # drag a cube on the mat with the mouse
    await pg.click('#bReset'); await pg.wait_for_timeout(200)
    a0=await E("__sim.cubeScreen(0)"); b0=await E("__sim.floorScreen(250,-130,-35)")
    await pg.mouse.move(a0['x'],a0['y']+4); await pg.mouse.down()
    for k in range(1,11): await pg.mouse.move(a0['x']+(b0['x']-a0['x'])*k/10,a0['y']+4+(b0['y']-a0['y'])*k/10)
    await pg.screenshot(path='/home/claude/tests/v6_drag.png',clip={'x':1080,'y':160,'width':420,'height':320})
    await pg.mouse.up(); c0=await E("__sim.cubes()[0]")
    ok('dragging a cube moves it on the mat (to about 250,-130)',abs(c0['x']-250)<6 and abs(c0['y']+130)<6 and abs(c0['z']+60)<1e-6,c0)
    r=await runx(chain(mv('dobot_jumpto',round(c0['x']),round(c0['y']),-35),'<block type="dobot_pump"><field name="io">1</field></block>',mv('dobot_jumpto',208,60,-10),'<block type="dobot_pump"><field name="io">0</field></block>'),False)
    cb=await E("__sim.cubes()")
    ok('the robot picks the moved cube and stacks it on another',r is True and abs(cb[0]['z']+35)<1e-6 and abs(cb[0]['x']-208)<1e-6,(r,cb[0],await pg.inner_text('#alarm')))
    await pg.click('#bReset'); await pg.wait_for_timeout(200)
    p=await E("__sim.cubeScreen(1)"); await pg.mouse.dblclick(p['x'],p['y']+4); await pg.wait_for_timeout(200)
    await pg.screenshot(path='/home/claude/tests/v8_dlg.png')
    vals=[await pg.input_value('#cq'+k) for k in 'XYZ']; c1=await E("__sim.cubes()[1]")
    ok('double-click a cube opens X Y Z with its position',pg.is_visible and vals==[str(c1['x']).rstrip('0').rstrip('.') if '.' in str(c1['x']) else str(c1['x']),str(c1['y']) if c1['y']%1 else str(int(c1['y'])),str(int(c1['z']+25))] ,(vals,c1))
    await pg.fill('#cqX','280'); await pg.fill('#cqY','120'); await pg.fill('#cqZ','-60'); await pg.click('#dr .pr'); await pg.wait_for_timeout(150)
    lowmsg=await pg.inner_text('#dp')
    await pg.fill('#cqZ','40'); await pg.click('#dr .pr'); await pg.wait_for_timeout(600); c1=await E("__sim.cubes()[1]")
    ok('typed position moves the cube; too-low Z is refused; a cube in the air falls',('too low' in lowmsg) and c1['x']==280 and c1['y']==120 and abs(c1['z']+60)<1e-6 and not await pg.is_visible('#dlg.on'),(lowmsg,c1))
    rr=await E("__sim.reachAt(__sim.TABLE)")
    ok('reach arcs on the mat come from the kinematics: R %.0f to %.0f mm'%tuple(rr),rr[0] and rr[1] and 100<rr[0]<200 and 280<rr[1]<360,rr)
    # zip save format
    await E("__sim.loadXml(__sim.EX.pick)")
    z=await E("""(async()=>{const x=__sim.xmlText();const blob=__sim.makeZip([{name:'pick.blockly',text:x},{name:'pick.py',text:__sim.pyText()}]);const buf=await blob.arrayBuffer();let s='';for(const c of new Uint8Array(buf))s+=String.fromCharCode(c);return {b64:btoa(s),x}})()""")
    zf=zipfile.ZipFile(io.BytesIO(base64.b64decode(z['b64'])))
    ok('Save: valid zip with pick.blockly (plain Blockly XML like DobotStudio)',zf.testzip() is None and zf.read('pick.blockly').decode()==z['x'] and z['x'].startswith('<xml xmlns="http://www.w3.org/1999/xhtml">'))
    pathlib.Path('/tmp/t').mkdir(exist_ok=True); pathlib.Path('/tmp/t/pick.zip').write_bytes(base64.b64decode(z['b64']))
    for fn in ['/tmp/t/pick.zip','/mnt/user-data/uploads/DobotStudio/config/bystore/Example.blockly']:
        await E("__sim.ws.clear()"); await pg.set_input_files('#file',fn); await pg.wait_for_function("__sim.ws.getAllBlocks().length>3",timeout=5000)
    ok('Open: .zip and DobotStudio .blockly files load',(await E("__sim.ws.getAllBlocks().length"))>3)
    await E("__sim.loadXml(__sim.EX.pick)"); x_before=await E("__sim.xmlText()")
    await pg.select_option('#look','dark'); await pg.wait_for_timeout(200)
    cols=await E("[...new Set(__sim.ws.getAllBlocks().filter(b=>b.type.startsWith('dobot_')).map(b=>b.getColour()))]")
    ok('Dark design: blocks coloured by folder, files unchanged',len(cols)>=3 and (await E("__sim.xmlText()"))==x_before,(cols,))
    await pg.screenshot(path='/home/claude/tests/v7_dark.png')
    await pg.click('.blocklyToolboxDiv >> text=DobotAPI'); await pg.wait_for_timeout(200); await pg.click('.blocklyToolboxDiv >> text=Motion'); await pg.wait_for_timeout(300); await pg.screenshot(path='/home/claude/tests/v7_dark_fly.png')
    await pg.click('.blocklyToolboxDiv >> text=DobotAPI'); await pg.wait_for_timeout(200)
    await pg.select_option('#look','ds'); await pg.wait_for_timeout(200)
    cols=await E("[...new Set(__sim.ws.getAllBlocks().filter(b=>b.type.startsWith('dobot_')).map(b=>b.getColour()))]")
    ok('DobotStudio design restores the original colour',cols==['#a55b80'],cols)
    # camera can't go under the floor
    await pg.click('#bReset'); await pg.wait_for_timeout(200)
    vb=await pg.locator('#view canvas').bounding_box(); cx=vb['x']+vb['width']*0.15; cy=vb['y']+vb['height']*0.2
    await pg.mouse.move(cx,cy); await pg.mouse.down()
    for k in range(1,21): await pg.mouse.move(cx,cy-k*25)
    await pg.mouse.up(); await pg.wait_for_timeout(200)
    ci=await E("__sim.camInfo()")
    ok('3D view: dragging the view down stops at the floor (camera stays above the table)',ci['y']>0 and ci['polar']<math.pi/2,ci)
    await pg.screenshot(path='/home/claude/tests/v11_floor.png',clip={'x':vb['x'],'y':vb['y'],'width':vb['width'],'height':vb['height']})
    await pg.click('#bView'); await pg.wait_for_timeout(100)
    # zoom buttons in the 3D view
    await pg.click('#bView'); d0=await E("__sim.camDist()")
    await pg.click('#bZin'); await pg.click('#bZin'); d1=await E("__sim.camDist()")
    await pg.click('#bZout'); await pg.click('#bZout'); await pg.click('#bZout'); d2=await E("__sim.camDist()")
    for _ in range(40): await pg.click('#bZin')
    dmin=await E("__sim.camDist()")
    ok('+ and - buttons zoom the robot view in and out, and stop at the closest distance',d1<d0*0.8 and d2>d0 and abs(dmin-150)<1,(d0,d1,d2,dmin))
    await pg.click('#bView')
    # night mode
    bg=lambda sel: E(f"getComputedStyle(document.querySelector('{sel}')).backgroundColor")
    w0=(await bg('#log'),await bg('#blocklyDiv')); c0=await E("__sim.ws.getAllBlocks().filter(b=>b.type.startsWith('dobot_')).map(b=>b.getColour())[0]||'#a55b80'")
    await pg.click('#bNight'); await pg.wait_for_timeout(150)
    n1=(await bg('#log'),await bg('#blocklyDiv')); c1=await E("__sim.ws.getAllBlocks().filter(b=>b.type.startsWith('dobot_')).map(b=>b.getColour())[0]||'#a55b80'")
    lab=await pg.inner_text('#bNight')
    nOp=await pg.evaluate("getComputedStyle(document.getElementById('op')).backgroundImage")
    nSc=await pg.evaluate("__sim.scene?__sim.scene.background.getHex():-1")
    await pg.screenshot(path='/home/claude/tests/v16_night.png')
    await pg.click('#bNight'); await pg.wait_for_timeout(150)
    dOp=await pg.evaluate("getComputedStyle(document.getElementById('op')).backgroundImage")
    ok('Night mode also darkens the Operation Panel and the 3D floor, and Day brings them back','34, 38, 45' in nOp and nOp!=dOp and (nSc in (-1,0x0f1115)),(nOp[:60],dOp[:60],hex(nSc) if nSc>=0 else nSc))
    ok('Night button turns the white areas dark and back; block colours stay',w0==('rgb(255, 255, 255)','rgb(255, 255, 255)') and n1==('rgb(30, 30, 30)','rgb(47, 47, 47)') and c0==c1 and 'Day' in lab and (await bg('#log'))=='rgb(255, 255, 255)',(w0,n1,c0,c1,lab))
    # Add cube: up to 8, every colour different
    await pg.click('#bReset'); await pg.wait_for_timeout(150)
    for _ in range(5): await pg.click('#bAddCube')
    cb=await E("__sim.cubes()"); dis=await pg.is_disabled('#bAddCube')
    cols=[c['c'] for c in cb]
    def apart(a,b): return abs(a['x']-b['x'])>=25 or abs(a['y']-b['y'])>=25
    ok('Add cube: stops at 8 cubes, all in different colours, none touching, all on the table',len(cb)==8 and len(set(cols))==8 and dis and all(apart(cb[i],cb[j]) for i in range(8) for j in range(i)) and all(abs(c['z']+60)<1e-6 for c in cb),(len(cb),cols,dis))
    reach=await E("__sim.cubes().every(c=>{const j=__sim.ik({x:c.x,y:c.y,z:-35,r:0});return !!j})")
    ok('every added cube can be reached by the arm',reach)
    await pg.screenshot(path='/home/claude/tests/v18_cubes.png',clip=await pg.locator('#view').bounding_box())
    await pg.click('#bReset'); await pg.wait_for_timeout(150)
    # drag a cube onto the bin to delete it
    await pg.click('#bReset'); await pg.click('#bAddCube'); await pg.wait_for_timeout(150)
    before=await E("__sim.cubes().map(c=>c.c)"); hid=not await pg.is_visible('#trash')
    a0=await E("__sim.cubeScreen(1)"); await pg.mouse.move(a0['x'],a0['y']+4); await pg.mouse.down(); await pg.mouse.move(a0['x']+5,a0['y']+8)
    shown=await pg.is_visible('#trash'); tb=await pg.locator('#trash').bounding_box()
    tx,ty=tb['x']+tb['width']/2,tb['y']+tb['height']/2
    for k in range(1,11): await pg.mouse.move(a0['x']+(tx-a0['x'])*k/10,a0['y']+(ty-a0['y'])*k/10)
    hot=await E("document.getElementById('trash').classList.contains('hot')")
    await pg.screenshot(path='/home/claude/tests/v20_trash.png',clip=await pg.locator('#view').bounding_box())
    await pg.mouse.up(); await pg.wait_for_timeout(150); after=await E("__sim.cubes().map(c=>c.c)")
    ok('dragging a cube shows a bin; dropping it there deletes that cube only',hid and shown and hot and len(after)==3 and before[1] not in after and not await pg.is_visible('#trash'),(hid,shown,hot,before,after))
    await pg.click('#bAddCube'); await pg.wait_for_timeout(100); after2=await E("__sim.cubes().map(c=>c.c)")
    ok('a new cube after deleting still gets a colour no other cube has',len(set(after2))==len(after2)==4,after2)
    await pg.click('#bReset'); await pg.wait_for_timeout(150)
    ok('Reset scene goes back to the 3 starting cubes and Add cube works again',len(await E("__sim.cubes()"))==3 and not await pg.is_disabled('#bAddCube'))
    # resizable windows
    async def drag(sel,dx,dy):
        b=await pg.locator(sel).bounding_box(); x=b['x']+b['width']/2; y=b['y']+b['height']/2
        await pg.mouse.move(x,y); await pg.mouse.down()
        for k in range(1,9): await pg.mouse.move(x+dx*k/8,y+dy*k/8)
        await pg.mouse.up(); await pg.wait_for_timeout(250)
    W=lambda sel,prop='offsetWidth': E(f"document.querySelector('{sel}').{prop}")
    s0,o0,l0,v0,bw0=await W('#side'),await W('#op'),await W('#log','offsetHeight'),await W('#view','offsetHeight'),await E("__sim.ws.getMetrics().viewWidth")
    await drag('#spSide',-120,0); await drag('#spOp',-100,0); await drag('#spLog',0,80); await drag('#spView',0,60)
    s1,o1,l1,v1,bw1=await W('#side'),await W('#op'),await W('#log','offsetHeight'),await W('#view','offsetHeight'),await E("__sim.ws.getMetrics().viewWidth")
    c=await E("(()=>{const c=document.querySelector('#view canvas');return [c.clientWidth,c.clientHeight]})()")
    ok('drag bars resize the windows: code +120, panel +100, log +80, 3D +60; Blockly and 3D follow',abs(s1-s0-120)<=2 and abs(o1-o0-100)<=2 and abs(l1-l0-80)<=2 and abs(v1-v0-60)<=2 and bw1<bw0-150 and abs(c[1]-(v1-2))<=3,(s0,s1,o0,o1,l0,l1,v0,v1,bw0,bw1,c))
    await pg.screenshot(path='/home/claude/tests/v10_resized.png')
    for sp in ['#spSide','#spOp','#spLog','#spView']: await pg.dblclick(sp)
    await pg.wait_for_timeout(200)
    ok('double-click on a bar does not change any size',(await W('#side'))==s1 and (await W('#op'))==o1 and abs((await W('#log','offsetHeight'))-l1)<=1 and (await W('#view','offsetHeight'))==v1)
    for k in ['side','op','log','view']: await E(f"__sim.applySize('{k}',null)")
    ok('no JS errors during tests',not errs,errs)
    # pictures
    await E("__sim.loadXml(__sim.EX.pick)"); await pg.click('#bReset')
    await pg.screenshot(path='/home/claude/tests/v4_main.png')
    await pg.click('.blocklyToolboxDiv >> text=DobotAPI'); await pg.wait_for_timeout(200); await pg.click('.blocklyToolboxDiv >> text=Motion'); await pg.wait_for_timeout(400)
    await pg.screenshot(path='/home/claude/tests/v4_motion.png')
    await ref.evaluate("Code.workspace.clear()"); await ref.click('text=DobotAPI'); await ref.wait_for_timeout(200); await ref.click('text=Motion'); await ref.wait_for_timeout(400)
    await ref.screenshot(path='/home/claude/tests/ref_motion.png')
    await br.close()
  f=[n for n,o in res if not o];print(f'\n{len(res)-len(f)}/{len(res)} passed');sys.exit(1 if f else 0)
asyncio.run(main())
