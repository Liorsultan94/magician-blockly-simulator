"""Real mouse and touch: dragging new blocks from the toolbox, moving blocks, editing fields, cubes and the camera (offline page, no sign-in)."""
import asyncio, pathlib
from playwright.async_api import async_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent; res=[]
def ok(n,c,i=''):
    res.append(bool(c));print('PASS' if c else 'FAIL',n,'' if c else str(i)[:900])
async def main():
   async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    pg=await br.new_page(viewport={'width':1536,'height':800}); pg.set_default_timeout(8000); errs=[];pg.on('pageerror',lambda e:errs.append(str(e))); E=pg.evaluate; m=pg.mouse
    await pg.goto('file://'+str(ROOT/'index.html')); await pg.wait_for_function('window.__sim'); await pg.click('#apps .app[data-a=Blockly]'); await pg.wait_for_timeout(200)
    async def drag(x,y,dx,dy):
        await m.move(x-3,y); await m.move(x,y); await pg.wait_for_timeout(40); await m.down(); await m.move(x+dx/2,y+dy/2,steps=4); await m.move(x+dx,y+dy,steps=4); await m.up(); await pg.wait_for_timeout(60)
    async def openCat(path):
        await E("__sim.ws.toolbox_.clearSelection()")
        for c in path:
            b=await pg.locator('.blocklyTreeRow',has=pg.locator(f'.blocklyTreeLabel:text-is("{c}")')).first.bounding_box()
            if c=='DobotAPI' and await pg.locator('.blocklyTreeLabel:text-is("Motion")').count() and await pg.locator('.blocklyTreeLabel:text-is("Motion")').first.is_visible(): continue
            await m.click(b['x']+60,b['y']+b['height']/2); await pg.wait_for_timeout(120)
    BL="""()=>{const v=document.getElementById('blocklyDiv').getBoundingClientRect();return __sim.ws.toolbox_.flyout_.workspace_.getTopBlocks(true).map(b=>{const r=b.svgPath_.getBoundingClientRect();return{t:b.type,x:r.x,y:r.y,w:r.width,h:r.height,on:r.y>v.y&&r.y+20<v.bottom}}).filter(b=>b.on)}"""
    bad=[]; n=0
    for path in [['Logic'],['Loops'],['Math'],['Text'],['Lists'],['Colour'],['DobotAPI','Basic'],['DobotAPI','Config'],['DobotAPI','Motion'],['DobotAPI','I/O'],['DobotAPI','Additional']]:
        await openCat(path); bl=await E(BL)
        if not bl: bad.append((path,'the category did not open')); continue
        for i in sorted({0,len(bl)//2,len(bl)-1}):
            for spot in ['corner','low']:
                await E("__sim.ws.clear()"); await openCat(path); L=await E(BL)
                if len(L)<=i: bad.append((path[-1],i,'did not open again')); continue
                b=L[i]
                x,y=(b['x']+12,b['y']+6) if spot=='corner' else (b['x']+5,b['y']+min(b['h'],24)-6)
                await drag(x,y,max(30,700-x),(480-y)*.6); got=await E("__sim.ws.getTopBlocks().map(b=>b.type)"); n+=1
                if got!=[b['t']]: bad.append((path[-1],b['t'],spot,got))
    ok(f'{n} drags of a new block from 11 toolbox categories: each one lands in the program',n>40 and not bad,bad)
    # moving, typing, dropdown: at the first press, also on a stack that was not selected and lies behind another one
    S="""<xml><block type="dobot_goto" id="a" x="60" y="40"><value name="xBias"><shadow type="math_number" id="n"><field name="NUM">200</field></shadow></value><next><block type="dobot_pump" id="b"><field name="io">1</field></block></next></block><block type="dobot_home" id="c" x="60" y="260"></block><block type="dobot_home" id="d" x="300" y="260"></block></xml>"""
    await E("x=>{__sim.loadXml(x)}",S); at=lambda i:E("i=>{const r=__sim.ws.getBlockById(i).svgPath_.getBoundingClientRect();return[r.x,r.y,r.width,r.height]}",i); pos=lambda i:E("i=>{const q=__sim.ws.getBlockById(i).getRelativeToSurfaceXY();return[q.x,q.y]}",i)
    q0=await pos('c'); r=await at('c'); await drag(r[0]+20,r[1]+12,100,75); q1=await pos('c'); ok('a block moves with the mouse',abs(q1[0]-q0[0]-100)<30 and abs(q1[1]-q0[1]-75)<30,(q0,q1))
    q0=await pos('b'); r=await at('b'); await drag(r[0]+30,r[1]+12,200,60); ok('a block in the middle of a stack comes off with the mouse',await E("!__sim.ws.getBlockById('b').getParent()"))
    r=await at('n'); await m.click(r[0]+r[2]/2,r[1]+r[3]/2); await pg.wait_for_timeout(150); await pg.keyboard.type('215'); await pg.keyboard.press('Enter'); ok('one click on a number opens it for typing',await E("__sim.ws.getBlockById('n').getFieldValue('NUM')")=='215',await E("__sim.ws.getBlockById('n').getFieldValue('NUM')"))
    await E("()=>{Blockly.selected&&Blockly.selected.unselect()}"); f=await E("()=>{const r=[].concat(...__sim.ws.getBlockById('b').inputList.map(i=>i.fieldRow)).find(f=>f.name==='io').fieldGroup_.getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]}"); await m.click(*f); await pg.wait_for_timeout(200)
    await pg.locator('.blocklyWidgetDiv .goog-menuitem',has_text='OFF').click(); ok('one click on a dropdown opens it, and the choice is taken',await E("__sim.ws.getBlockById('b').getFieldValue('io')")=='0')
    order=await E("""()=>{const s=__sim.ws,c=s.getCanvas();s.getBlockById('c').select();const o=c.lastChild===s.getBlockById('c').getSvgRoot();s.getBlockById('d').select();return[o,c.lastChild===s.getBlockById('d').getSvgRoot(),c.querySelectorAll(':scope>g').length]}"""); ok('the selected block is still drawn in front of the others',order[:2]==[True,True] and order[2]>=4,order)
    r=await at('d'); t=await E("()=>{const r=document.querySelector('.blocklyToolboxDiv').getBoundingClientRect();return[r.x+40,r.y+300]}"); await drag(r[0]+20,r[1]+12,t[0]-r[0]-20,t[1]-r[1]-12); ok('a block dropped on the toolbox is deleted',not await E("!!__sim.ws.getBlockById('d')"))
    # cubes and camera
    c=await E("(()=>{const q=__sim.cubeScreen(1);return Array.isArray(q)?q:[q.x,q.y]})()"); c0=await E("__sim.cubes().map(c=>[c.x,c.y])"); await drag(c[0],c[1],40,20); c1=await E("__sim.cubes().map(c=>[c.x,c.y])"); ok('a cube moves with the mouse, the others stay',c0[1]!=c1[1] and c0[0]==c1[0] and c0[2]==c1[2],(c,c0,c1))
    v=await pg.locator('#view').bounding_box(); g0=await E("JSON.stringify(__sim.cubeScreen(0))"); await drag(v['x']+30,v['y']+v['height']-60,60,-10); await pg.wait_for_timeout(300); ok('dragging the floor turns the camera',g0!=await E("JSON.stringify(__sim.cubeScreen(0))"))
    ok('no JS errors',not errs,errs); await br.close()
   print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
