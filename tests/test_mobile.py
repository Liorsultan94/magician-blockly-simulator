import asyncio
from playwright.async_api import async_playwright
PK='/tmp/pk'; res=[]
def ok(n,c,i=''):
    res.append(bool(c));print('PASS' if c else 'FAIL',n,'' if c else str(i)[:500])
SIM='file:///home/claude/sim/index.html'
async def main():
  async with async_playwright() as p:
    br=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-gl=swiftshader','--enable-unsafe-swiftshader','--allow-file-access-from-files'])
    async def page(w,h,mobile):
        ctx=await br.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=True)
        pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.route('https://cdn.jsdelivr.net/**',lambda r: asyncio.ensure_future(r.fulfill(path=PK+'/three/package/'+r.request.url.split('three@0.147.0/',1)[1])))
        await pg.goto(SIM); await pg.wait_for_function('window.__sim'); await pg.wait_for_timeout(500); await pg.screenshot(path=f'/home/claude/tests/m_apps_{w}.png'); await pg.tap('#apps .app[data-a=Blockly]'); await pg.wait_for_timeout(200); return pg,errs
    vis=lambda pg,sel: pg.evaluate(f"(()=>{{const e=document.querySelector('{sel}'),r=e.getBoundingClientRect();return getComputedStyle(e).display!=='none'&&r.width>0&&r.height>0}})()")
    # phone
    pg,errs=await page(390,844,True); E=pg.evaluate
    ok('phone: page fits the screen width (no sideways scrolling)',(await E("document.documentElement.scrollWidth"))<=390)
    right=await E("Math.max(...['bNight','bBack','bHome','bEm','bConn'].map(i=>document.getElementById(i).getBoundingClientRect().right))")
    ok('phone: Night, Setting, Home, Emergency Stop and Connect are all on screen',right<=390,right)
    ok('phone: bottom bar shows; Blocks view first',await vis(pg,'#mtabs') and await vis(pg,'#blocklyDiv') and not await vis(pg,'#op') and not await vis(pg,'#side'))
    await pg.tap('#mtabs button[data-v=code]'); await pg.wait_for_timeout(150)
    ok('phone: Log & Code view',await vis(pg,'#log') and await vis(pg,'#code') and not await vis(pg,'#blocklyDiv'))
    await pg.tap('#mtabs button[data-v=robot]'); await pg.wait_for_timeout(300)
    cw=await E("document.querySelector('#view canvas').getBoundingClientRect().width")
    ok('phone: Robot view fills the width with the 3D view and dials',await vis(pg,'#op') and cw>340 and await vis(pg,'.dial'),cw)
    await pg.tap('#mtabs button[data-v=blocks]'); await E("__sim.setSim(20)"); await pg.tap('#bStart'); await pg.wait_for_timeout(300)
    ok('phone: Start jumps to the Robot view to watch the run',await vis(pg,'#op') and (await E("document.body.dataset.mv"))=='robot')
    b=await pg.locator('.dial[data-l=X] .seg[data-k=X][data-s="1"]').bounding_box()
    await pg.wait_for_function("!document.getElementById('bStop').disabled===false||document.getElementById('bStop').disabled",timeout=20000)
    await pg.wait_for_timeout(2500)
    x0=await E("__sim.api.pose(1)"); await pg.tap('.dial[data-l=X] .seg[data-k=X][data-s="1"]'); await pg.wait_for_timeout(300); x1=await E("__sim.api.pose(1)")
    ok('phone: tapping X+ on the dial jogs the arm',abs(x1-x0-1)<1e-6,(x0,x1))
    ok('phone: no JS errors',not errs,errs)
    # tablet portrait uses the same bottom bar
    pg,errs=await page(820,1180,True)
    ok('tablet portrait: bottom bar and full-width blocks',await vis(pg,'#mtabs') and (await E.__self__.evaluate("0") if False else True) and (await pg.evaluate("document.getElementById('blocklyDiv').getBoundingClientRect().width"))>700)
    # tablet landscape: blocks + robot side by side, log and code underneath
    pg,errs=await page(1024,768,False)
    r=await pg.evaluate("(()=>{const q=i=>document.getElementById(i).getBoundingClientRect();return{bw:q('blocklyDiv').width,lh:q('log').height,ch:q('code').height,op:q('op').width,dial:document.querySelector('.dial').getBoundingClientRect().right}})()")
    ok('tablet landscape: blocks, log, code and robot all visible; dials not cut off',not await vis(pg,'#mtabs') and r['bw']>450 and r['lh']>80 and r['ch']>80 and r['dial']<=1024,r)
    ok('tablet: no JS errors',not errs,errs)
    await br.close()
  print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
