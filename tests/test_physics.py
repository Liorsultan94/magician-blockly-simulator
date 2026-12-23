"""Tools, contact, collisions, alarms, calibration, sensors, conveyor and the check before the real robot (offline page, no sign-in)."""
import asyncio, json, pathlib
from playwright.async_api import async_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent; res=[]
def ok(n,c,i=''):
    res.append(bool(c));print('PASS' if c else 'FAIL',n,'' if c else str(i)[:700])
N=lambda v:f'<shadow type="math_number"><field name="NUM">{v}</field></shadow>'
def chain(*bl):
    out=''
    for b in reversed(bl): out=b[:-8]+(f'<next>{out}</next>' if out else '')+'</block>'
    return '<xml>'+out+'</xml>'
val=lambda t,**k:f'<block type="{t}">'+''.join(f'<value name="{a}">{N(v)}</value>' for a,v in k.items())+'</block>'
fld=lambda t,**k:f'<block type="{t}">'+''.join(f'<field name="{a}">{v}</field>' for a,v in k.items())+'</block>'
J=lambda x,y,z:val('dobot_jumpto',xBias=x,yBias=y,zBias=z)
M=lambda x,y,z:val('dobot_goto',xBias=x,yBias=y,zBias=z)
pump=lambda v:fld('dobot_pump',io=v); grip=lambda v:fld('dobot_gripper',io=v); HOME='<block type="dobot_home"></block>'
var=lambda v:f'<block type="variables_get"><field name="VAR">{v}</field></block>'
show=lambda b:f'<block type="text_print"><value name="TEXT">{b}</value></block>'
async def main():
   async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    pg=await br.new_page(viewport={'width':1400,'height':900}); pg.set_default_timeout(8000); errs=[];pg.on('pageerror',lambda e:errs.append(str(e))); E=pg.evaluate
    await pg.goto('file://'+str(ROOT/'index.html')); await pg.wait_for_function('window.__sim'); await E("()=>{__sim.openApp();__sim.setSim(12);window.__lg=()=>[...document.querySelectorAll('#log div')].map(d=>d.textContent)}")
    async def run(xml,reset=True):
        if reset: await pg.click('#bReset')
        return await E("""async x=>{__sim.loadXml(x);const n=__lg().length,ok=await __sim.run();return{ok,log:__lg().slice(n).join('\\n'),cubes:__sim.cubes().map(c=>({...c})),held:__sim.S.held,red:document.querySelectorAll('.badblk').length}}""",xml)
    async def tool(t): await pg.select_option('#tool',t)
    # ---- suction
    r=await run(chain(pump(1),J(200,0,-35),J(200,0,20)))
    ok('suction ON before going down: the cup takes the cube when it touches it',r['ok'] and r['held']==1 and abs(r['cubes'][1]['z']+5)<1e-6,r)
    r=await run(chain(J(200,0,-30),pump(1)))
    ok('5 mm above the cube: nothing is picked, and the log says why',r['held'] is None and '5.0 mm above' in r['log'],r)
    r=await run(chain(J(200,9,-35),pump(1)))
    ok('9 mm off the middle: nothing is picked, and the log says why',r['held'] is None and '9.0 mm away' in r['log'],r)
    r=await run(chain(J(200,4,-35),pump(1),J(260,0,-35),pump(0)))
    ok('a cube picked 4 mm off the middle is put down 4 mm off',abs(r['cubes'][1]['y']+4)<1e-6 and abs(r['cubes'][1]['x']-260)<1e-6 and abs(r['cubes'][1]['z']+60)<1e-6,r)
    r=await run(chain(J(200,0,-35),pump(1),J(200,42,-10),pump(0)))
    ok('a cube left with its middle over the edge falls off; one more than half over stays',abs(r['cubes'][1]['z']+60)<1e-6 and 'fell off' in r['log'],r)
    r=await run(chain(J(200,0,-35),pump(1),J(200,55,-10),pump(0))); ok('   (5 mm off the middle: it stays on top)',abs(r['cubes'][1]['z']+35)<1e-6,r)
    r=await run(chain(J(200,8,-35),pump(1),J(200,8,20))); ok('8 mm off the middle: it holds, and the log warns that the real one may slip',r['held']==1 and '8 mm away from its middle' in r['log'] and 'may slip' in r['log'],r)
    r=await run(chain(J(200,0,-40),pump(1),J(260,0,-35),pump(0))); ok('the cup may be pressed 5 mm into a cube, as in class',r['ok'] and abs(r['cubes'][1]['x']-260)<1e-6 and abs(r['cubes'][1]['z']+60)<1e-6,r)
    r=await run(chain(M(200,0,-28),M(200,0,-42))); ok('7 mm is too much: collision',not r['ok'] and 'green cube' in r['log'],r)
    r=await run(chain(J(200,120,-35),pump(1),J(200,120,20),pump(0))); ok('no cube there at all: the log says so and gives the nearest one','no cube at X 200 Y 120' in r['log'] and 'blue cube (X 200 Y 60, top Z -35)' in r['log'] and r['log'].count('SuctionCup')==0,r)
    r=await run(chain(M(200,0,40),pump(1),M(200,120,40),pump(0))); ok('ON and OFF high in the air: the log says that nothing was held','without having held a cube' in r['log'],r)
    r=await run(chain(M(200,0,40),pump(1),M(200,0,-35),M(200,0,40),pump(0))); ok('ON high above and then down to the cube: no needless warning','cup' not in r['log'].lower().replace('suctioncup','') and 'without' not in r['log'],r)
    # Lior's program: four cubes in a square, x1+(5+i) moves only 1 mm each time; x1+25*... reaches them all
    sq=[[75,-250],[100,-250],[75,-225],[100,-225]]; setq="a=>{document.getElementById('bReset').click();__sim.setCubes(a.map(([x,y],i)=>({x,y,z:-60,c:__sim.PALETTE[i]})))}"
    await E(setq,sq); r=await run(chain(*[b for i in range(1,5) for b in (J(80+i,-245+i,-35),pump(1),val('dobot_move',xBias=0,yBias=0,zBias=50),J(200+i,100+i,-35),pump(0))]),False); ok('a square of cubes, almost the same point four times: one cube moves and the log explains the other three',r['ok'] and sum(c['y']>0 for c in r['cubes'])==1 and r['log'].count('holds nothing')==3,r)
    await E(setq,sq); r=await run(chain(*[b for i,(x,y) in enumerate(sq) for b in (J(x,y,-35),pump(1),val('dobot_move',xBias=0,yBias=0,zBias=50),J(200,100,-35+25*i),pump(0))]),False); ok('a square of touching cubes, each at its own point: all four are picked and stacked',r['ok'] and sorted(round(c['z']) for c in r['cubes'])==[-60,-35,-10,15] and 'nothing' not in r['log'],r)
    # ---- Save cubes / Restore cubes
    await pg.click('#bReset'); off0=await pg.is_disabled('#bCubesBack'); C="__sim.cubes().map(c=>[c.x,c.y,c.z,c.r,c.c])"
    await E("()=>{const P=__sim.PALETTE;__sim.setCubes([{x:75,y:-250,z:-60,c:P[3]},{x:100,y:-250,z:-60,c:P[5]},{x:100,y:-250,z:-35,c:P[0]},{x:250,y:90,z:-60,r:30,c:P[7]}])}"); want=await E(C)
    await pg.click('#bCubesSave'); r=await run(chain(J(75,-250,-35),pump(1),M(75,-250,20),J(200,100,-35),pump(0)),False); moved=await E(C); await pg.click('#bAddCube'); await pg.click('#bCubesBack')
    ok('Save cubes, a run, Add cube, Restore cubes: the same number, places, turns and colours',off0 and r['ok'] and moved!=want and await E(C)==want and '4 cubes saved' in r['log']+await pg.inner_text('#log'),(off0,r,await E(C)))
    await pg.click('#bReset'); await run(chain(J(200,0,-35),pump(1),M(200,0,40)),False); await pg.click('#bCubesBack')
    ok('a cube in the air is let go when the cubes are restored',await E(C)==want and await E("__sim.S.held")==None and not await E("__sim.S.suck"))
    r=await run(chain(M(250,140,20),M(250,140,-50)),False); await E("()=>__sim.setCubes([{x:250,y:0,z:-60,c:__sim.PALETTE[0]}])"); p0=await E("__sim.api.pose(1)")
    await E("()=>{const s=__sim,j=s.ik({x:250,y:90,z:-50,r:0});s.S.j={...s.S.j,...j}}"); await pg.click('#bCubesBack')
    ok('the arm stands where a cube goes back: it moves to Home, not through the cube',await E(C)==want and abs(await E("__sim.api.pose(5)"))<1e-6 and 'moved to Home' in await pg.inner_text('#log'),p0)
    await E("()=>{__sim.setSim(1);__sim.loadXml(`"+chain(M(200,100,30),M(200,-100,30),M(200,100,30)).replace('`','')+"`);__sim.run()}"); await pg.wait_for_timeout(200)
    ok('while the program runs both buttons are off',await pg.is_disabled('#bCubesSave') and await pg.is_disabled('#bCubesBack')); await pg.click('#bStop'); await pg.wait_for_function("!document.getElementById('bCubesBack').disabled"); await E("__sim.setSim(12)")
    await pg.reload(); await pg.wait_for_function('window.__sim'); await E("__sim.openApp()"); await pg.click('#bCubesBack'); ok('the saved cubes are still there after the page is opened again',await E(C)==want,await E(C))
    await E("()=>{localStorage.clear();__sim.setSim(12);window.__lg=()=>[...document.querySelectorAll('#log div')].map(d=>d.textContent)}")
    # ---- alarm
    r=await run(chain(M(250,0,20),M(250,0,-70)))
    ok('hitting the table: alarm, and the block that did it is outlined and named','table' in r['log'] and r['red']==1 and 'Z -70' in r['log'],r)
    r=await run(chain(HOME),False); ok('after the alarm a Home program works without Reset scene',r['ok'] and r['red']==0,r)
    await run(chain(M(250,0,-70)),True); await E("()=>{document.getElementById('bHome').click()}"); await pg.wait_for_function("Math.abs(__sim.S.j.j2-45)<1e-6&&Math.abs(__sim.S.j.j3-45)<1e-6",timeout=6000)
    ok('after the alarm the Home button works at the first press',not await pg.is_visible('#alarm'))
    await run(chain(M(250,0,-70)),True); z0=await E("__sim.api.pose(3)"); bb=await pg.locator('.dial .seg[data-k=Z][data-s="1"]').bounding_box()
    await pg.locator('.dial .seg[data-k=Z][data-s="1"]').dispatch_event('pointerdown',{'button':0,'pointerId':1}); await pg.wait_for_timeout(100); await pg.locator('.dial .seg[data-k=Z][data-s="1"]').dispatch_event('pointerup',{'pointerId':1}); await pg.wait_for_timeout(150)
    ok('after the alarm the dials can lift the tool',(await E("__sim.api.pose(3)"))>z0+0.9,(z0,await E("__sim.api.pose(3)")))
    # ---- whole arm
    r=await run('<xml>'+val('dobot_setjointangle',Joint1=0,Joint2=0,Joint3=90)+'</xml>'); ok('the arm cannot fold into its own base','robot base' in r['log'] and not r['ok'],r)
    r=await run(chain(val('dobot_setptpoordinateparams',Velocity=100000,Acceleration=1000000),M(200,-100,-50),M(200,100,-50)))
    ok('at a very high speed nothing on the way is skipped','red cube' in r['log'] and not r['ok'],r)
    await E("()=>{__sim.setCubes([0,1,2,3,4,5,6,7].map(i=>({x:100,y:-75,z:-60+25*i,c:__sim.PALETTE[i]})))}")
    r=await run(chain(M(200,-150,-20)),False); ok('the forearm hits a tower that the tool misses',not r['ok'] and ('forearm' in r['log'] or 'holder' in r['log'] or 'wrist' in r['log'] or 'rear arm' in r['log']),r)
    ok('no false alarm at Home and in the examples',(await E("(()=>{document.getElementById('bReset').click();return __sim.PHYS.hit})()")) is None)
    # ---- examples: every one runs clean
    for k,want in {'pick':(260,0,-60),'grip':(260,0,-60)}.items():
        r=await E("async k=>{document.getElementById('bReset').click();__sim.ws.clear();await __sim.loadExample(k);const ok=await __sim.run();const c=__sim.cubes()[0];return{ok,c:[c.x,c.y,c.z],a:document.getElementById('alarm').textContent}}",k)
        ok(f'example {k} runs and the cube lands at {want}',r['ok'] and all(abs(a-b)<0.01 for a,b in zip(r['c'],want)),r)
    # ---- gripper
    await tool('Gripper'); r=await run(chain(J(200,0,-50),grip(1),J(200,0,20)))
    ok('gripper: goes down around the cube to its middle and holds it there',r['ok'] and r['held']==1 and abs(r['cubes'][1]['z']-10)<1e-6,r)
    r=await run(chain(J(200,0,-35),grip(1))); ok('gripper closed on top of the cube holds nothing, and the log says how low to go',r['held'] is None and 'go lower' in r['log'],r)
    r=await run(chain(J(200,5,-50))); ok('gripper 5 mm to the side: a jaw hits the cube',not r['ok'] and 'jaw' in r['log'],r)
    r=await run(chain(M(200,0,0),val('dobot_setr',R=45),M(200,0,-50))); ok('gripper turned 45 degrees does not fit around the cube',not r['ok'] and 'jaw' in r['log'],r)
    r=await run(chain(J(200,0,-35),pump(1))); ok('SuctionCup block with the Gripper on the arm: nothing is held and the log says so',r['held'] is None and 'Gripper' in r['log'],r)
    await tool('Laser'); q=await E("(()=>{const s=__sim;s.api.endType('70');s.setJ(s.ik({x:220,y:0,z:0,r:0}));const g=s.gfx();return[s.phys(s.S.j).x,g.tip[0]]})()"); ok('Laser: X 220 really puts the laser at X 220',abs(q[0]-220)<1e-6 and abs(q[1]-220)<1e-3,q)
    await tool('SuctionCup')
    # ---- calibration
    await pg.click('#bReset'); await pg.click('#bSetup'); await pg.fill('#suSuctionCup','-10'); await pg.click('#setup .pr'); bad=await pg.inner_text('#suErr')
    await pg.fill('#suSuctionCup','-48.5'); await pg.fill('#suCube','30'); await pg.click('#setup .pr'); await pg.wait_for_timeout(150)
    s=await E("({t:__sim.TABLE,c:__sim.CUBE,z:__sim.cubes().map(c=>c.z),n:document.getElementById('calNote').textContent,g:(()=>{__sim.setJ(__sim.ik({x:200,y:0,z:-18.5,r:0}));const g=__sim.gfx(),q=__sim.phys(__sim.S.j),w=__sim.W(q.x,q.y,q.z);return Math.hypot(g.tip[0]-w.x,g.tip[1]-w.y,g.tip[2]-w.z)+Math.abs(g.tip[1]-30)})()})")
    ok('Setup: a wrong number is refused; the measured table and cube size move the table, the cubes and the drawing','-90 to -20' in bad and s['t']==-48.5 and s['c']==30 and s['z']==[-48.5]*3 and '-48.5' in s['n'] and '-18.5' in s['n'] and s['g']<1e-3,(bad,s))
    r=await E("async()=>{document.getElementById('bReset').click();__sim.ws.clear();await __sim.loadExample('stack');const ok=await __sim.run();return{ok,z:__sim.cubes().map(c=>c.z).sort((a,b)=>a-b)}}")
    ok('the Stack example follows the measured height and cube size',r['ok'] and all(abs(a-b)<1e-6 for a,b in zip(r['z'],[-48.5,-18.5,11.5])),r)
    await pg.reload(); await pg.wait_for_function('window.__sim'); await E("()=>{__sim.openApp();__sim.setSim(12);window.__lg=()=>[...document.querySelectorAll('#log div')].map(d=>d.textContent)}")
    ok('the measurements are still there after a reload',await E("__sim.TABLE")==-48.5 and await E("__sim.CUBE")==30)
    await pg.click('#bSetup'); await pg.click('#suDef'); await pg.click('#setup .pr'); await pg.wait_for_timeout(100); ok('Defaults brings back -60 and 25',await E("__sim.TABLE")==-60 and await E("__sim.CUBE")==25)
    # ---- sensors and conveyor
    r=await E("async()=>{__sim.ws.clear();await __sim.loadExample('sort');const ok=await __sim.run();return{ok,c:__sim.cubes().map(c=>[c.c,Math.round(c.x),Math.round(c.y)])}}")
    ok('Sort by color: red, green and blue go to their own places',r['ok'] and [c[2] for c in r['c']]==[-50,0,50] and all(c[1]==265 for c in r['c']),r)
    r=await E("""()=>{const s=__sim;s.useCell({color:true});s.api.sensor('color','1','1');const o={};for(const c of s.PALETTE){s.setCubes([{x:150,y:-180,z:-40,c}]);o[c]=[0,1,2].map(k=>s.api.color(String(k))).join('')}s.api.sensor('color','0','1');o.off=s.api.color('1');s.setCubes([]);return o}""")
    ok('color sensor: 1 only for clear red, green, blue; 0 for yellow, purple, cyan; 0 when it is off',r[str(0xe53935)]=='100' and r[str(0x43a047)]=='010' and r[str(0x1e88e5)]=='001' and r[str(0xfdd835)]=='000' and r[str(0x8e24aa)]=='000' and r[str(0x00acc1)]=='000' and r['off']==0,r)
    r=await E("""()=>{const s=__sim;s.useCell({photo:true,px:200,py:200});s.api.sensor('photo','1','1');const at=y=>{s.setCubes([{x:200,y,z:-60,c:s.PALETTE[0]}]);return s.api.photo('1')};const o=[at(140),at(60)];at(140);o.push(s.api.photo('0'));return o}""")
    ok('photoelectric sensor: sees a cube 50 mm away, not 130 mm away, and only on its own port',r==[1,0,0],r)
    await E("()=>{__sim.setSim(1)}"); r=await E("""async()=>{const s=__sim;s.useCell({conv:true});s.setCubes([{x:0,y:190,z:0,c:s.PALETTE[0]},{x:200,y:0,z:-60,c:s.PALETTE[1]}]);s.api.belt('0',100);const t=performance.now();await new Promise(r=>setTimeout(r,1200));const x=s.cubes()[0].x,dt=(performance.now()-t)/1000;s.api.belt('0',0);const x1=s.cubes()[0].x;await new Promise(r=>setTimeout(r,200));return{x,dt,still:Math.abs(s.cubes()[0].x-x1)<1e-9,other:s.cubes()[1].x}}""")
    ok('conveyor: 100 mm/s carries the cube about 100 mm in a second, and stops at speed 0',abs(r['x']/r['dt']-100)<15 and r['still'] and r['other']==200,r)
    await E("()=>{__sim.setSim(8)}"); r=await E("""async()=>{const s=__sim;s.setCubes([{x:300,y:190,z:0,c:s.PALETTE[0]}]);s.api.belt('0',100);await new Promise(r=>setTimeout(r,900));s.api.belt('0',0);return s.cubes()[0]}""")
    ok('a cube that reaches the end of the conveyor falls on the table',abs(r['z']+60)<1e-6 and r['x']>330,r)
    await E("()=>{__sim.setSim(1);document.getElementById('bReset').click()}"); r=await E("async()=>{__sim.ws.clear();__sim.loadExample('belt');await new Promise(r=>setTimeout(r,50));__sim.S.ratio=100;const ok=await __sim.run();const c=__sim.cubes()[2];return{ok,c:[c.x,c.y,c.z],l:__lg().slice(-3)}}")
    ok('Conveyor and sensor: the belt stops at the sensor and the arm takes the cube off it',r['ok'] and abs(r['c'][0]-260)<8 and abs(r['c'][1])<8 and abs(r['c'][2]+60)<1e-6,r)
    await E("()=>{__sim.useCell({});__sim.setSim(12)}")
    # ---- check before the real robot
    r=await run('<xml><block type="dobot_goto"><value name="xBias">'+N(200)+'</value><value name="yBias">'+N(0)+var('side')+'</value><value name="zBias">'+N(0)+'</value></block></xml>')
    ok('a variable without a value: warned before the run and at the block',r['ok'] and r['log'].count('Check:')==2 and '"side"' in r['log'],r)
    r=await run('<xml><block type="variables_set"><field name="VAR">t</field><value name="VALUE"><block type="math_number"><field name="NUM">0.1</field></block></value><next><block type="dobot_delaytime"><value name="time">'+N(1)+var('t')+'</value></block></next></block></xml>'); ok('Delaytime with a variable: warned about dSleep(NaN)','dSleep(NaN)' in r['log'],r)
    r=await run(chain('<block type="dobot_PrintInfo"></block>',show(fld('dobot_get_colorseneor',NAME=0)))); ok('empty PrintInfo and IdentifyColor without SetColorSensor: warned','PrintInfo is empty' in r['log'] and 'SetColorSensor' in r['log'],r)
    r=await E("async()=>{const o=[];for(const k of['pick','stack','square','dsx','grip','sort','belt']){__sim.ws.clear();await __sim.loadExample(k);o.push(...__sim.preCheck())}return o}"); ok('the examples give no warnings',r==[],r)
    # ---- program logic like Python
    r=await run('<xml>'+show('<block type="math_modulo"><value name="DIVIDEND">'+N(-7)+'</value><value name="DIVISOR">'+N(3)+'</value></block>')+'</xml>'); ok('remainder of -7 by 3 is 2, as in Python',r['log'].startswith('2'),r)
    r=await run('<xml><block type="procedures_defreturn"><field name="NAME">three</field><value name="RETURN"><block type="lists_create_with"><mutation items="1"></mutation><value name="ADD0"><block type="math_number"><field name="NUM">3</field></block></value></block></value></block>'+show('<block type="lists_getIndex"><mutation statement="false" at="false"></mutation><field name="MODE">GET</field><field name="WHERE">FIRST</field><value name="VALUE"><block type="procedures_callreturn"><mutation name="three"></mutation></block></value></block>')+'</xml>'); ok('first item of a list that a function returns',r['log'].startswith('3'),r)
    ok('no JS errors',not errs,errs); await br.close()
   print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
