"""Working together from screens of different sizes: one person on each device of a pair, in the same shared room.
Checks the request pop-up, the room bar (tabs, eye, Chat, Leave room), the people list, live sync both ways,
the own-program tab, the shared run and leaving - on phones, tablets and a laptop."""
import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
PK = '/tmp/pk'; res = []; OUT = '/home/claude/tests/room_devices'; os.makedirs(OUT, exist_ok=True)
def ok(n, c, i=''):
    res.append(bool(c)); print('PASS' if c else 'FAIL', n, '' if c else str(i)[:700])
MOCK = open('/home/claude/magician-blockly-simulator/tests/mockfb.js').read()
DEV = {'iPhone SE': (375, 667, True), 'Galaxy S20': (360, 800, True), 'Pixel 7': (412, 915, True), 'Phone landscape': (844, 390, True),
       'iPad mini': (768, 1024, True), 'iPad landscape': (1180, 820, True), 'Galaxy Tab landscape': (1280, 800, True), 'Laptop': (1366, 768, False)}
PAIRS = [('Laptop', 'iPhone SE'), ('Galaxy S20', 'iPad landscape'), ('iPad mini', 'Phone landscape'), ('Pixel 7', 'iPhone SE'), ('Galaxy Tab landscape', 'iPad mini')]
VIS = """(sel)=>{const e=document.querySelector(sel);if(!e)return false;const r=e.getBoundingClientRect(),s=getComputedStyle(e);
 return s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0&&r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1}"""
OVERLAP = """()=>{const r=[...document.querySelectorAll('#roomBar>button')].filter(e=>e.getBoundingClientRect().width>0).map(e=>[e.id,e.getBoundingClientRect()]);const bad=[];
 for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i][1],b=r[j][1];if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1)bad.push(r[i][0]+'/'+r[j][0])}return bad}"""
WIDE = "document.documentElement.scrollWidth<=innerWidth+1&&document.body.scrollWidth<=innerWidth+1"
NEWB = "(id=>{const b=__sim.ws.newBlock('math_number',id);b.initSvg();b.render();b.moveBy(60,300)})"

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', '8776', '--bind', '127.0.0.1'], cwd='/home/claude/magician-blockly-simulator', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            for n, (da, db) in enumerate(PAIRS):
                br = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
                # one browser context per pair so both pages share the mock database; each page gets its own screen size
                ctx = await br.new_context(has_touch=True); ctx.set_default_timeout(9000)
                await ctx.route('https://cdn.jsdelivr.net/**', lambda r: asyncio.ensure_future(r.fulfill(path=PK + '/three/package/' + r.request.url.split('three@0.147.0/', 1)[1])))
                errs = []; fails = []
                def chk(label, cond, info=''):
                    if not cond: fails.append(f'{label} {str(info)[:200]}')
                async def user(uid, name, dev):
                    w, h, _ = DEV[dev]; pg = await ctx.new_page(); await pg.set_viewport_size({'width': w, 'height': h})
                    pg.on('pageerror', lambda e: errs.append(f'{name}: {e}'))
                    await pg.add_init_script(f"window.__googleUser={{uid:'{uid}',displayName:'{name}',email:'{name.lower()}@x.com'}};" + MOCK)
                    await pg.goto('http://127.0.0.1:8776/index.html'); await pg.wait_for_function('window.__sim'); await pg.wait_for_timeout(400)
                    await pg.click('#gBtn'); await pg.wait_for_selector('#gate.on', state='hidden'); await pg.wait_for_timeout(300); return pg
                A = await user('u1', 'Lior', da); B = await user('u2', 'Dana', db)
                tag = f'{n+1}_{da}_{db}'.replace(' ', '')
                vA = lambda s: A.evaluate(VIS, s); vB = lambda s: B.evaluate(VIS, s)
                X = lambda P: P.evaluate("__sim.xmlText()")
                phone = lambda P: P.evaluate("getComputedStyle(document.getElementById('mtabs')).display!=='none'")
                # Lior opens the Lobby and invites Dana, who is working in Blockly
                await B.click('#apps .app[data-a=Blockly]'); await B.wait_for_timeout(300)
                await A.click('#apps .app[data-a=Lobby]'); await A.wait_for_timeout(600)
                chk('lobby: Invite button on screen', await vA('#lbOnline li button[aria-label="Invite to work together"]'))
                await A.click('#lbOnline li button[aria-label="Invite to work together"]'); await A.wait_for_timeout(900); await B.wait_for_timeout(500)
                chk('request pop-up with Accept and Decline fits on the other screen', await vB('#toast') and await vB('#toast .ok') and await vB('#toast .no'))
                await B.screenshot(path=f'{OUT}/{tag}_B1_request.png')
                await B.click('#toast .ok'); await B.wait_for_timeout(1300)
                for nm, P, v in (('owner', A, vA), ('guest', B, vB)):
                    chk(f'{nm}: room bar with both tabs, eye, Chat and Leave room on screen', all([await v(s) for s in ['#tabMine', '#tabRoom', '#bEye', '#roomChat', '#roomLeave']]), [s for s in ['#tabMine', '#tabRoom', '#bEye', '#roomChat', '#roomLeave'] if not await v(s)])
                    bad = await P.evaluate(OVERLAP); chk(f'{nm}: room bar buttons do not overlap', not bad, bad)
                    chk(f'{nm}: no sideways scrolling', await P.evaluate(WIDE))
                    chk(f'{nm}: eye shows 2', (await P.inner_text('#eyeN')) == '2')
                    await P.click('#bEye'); await P.wait_for_timeout(200)
                    chk(f'{nm}: people list fits on screen and names both', await v('#eyePop') and 'Lior' in await P.inner_text('#eyePop') and 'Dana' in await P.inner_text('#eyePop'))
                    if nm == 'owner': chk('owner: View only and Remove buttons on screen', await v('#eyePop .pr button.rm') and await P.evaluate("[...document.querySelectorAll('#eyePop .pr button')].every(b=>{const r=b.getBoundingClientRect();return r.right<=innerWidth&&r.left>=0})"))
                    await P.screenshot(path=f'{OUT}/{tag}_{"A" if nm=="owner" else "B"}2_room.png')
                    await P.click('#bEye'); await P.wait_for_timeout(150)
                chk('guest starts with the owner\'s blocks', (await X(A)) == (await X(B)))
                # live sync both ways
                await A.evaluate(NEWB + "('fromA')"); await B.wait_for_timeout(800)
                await B.evaluate(NEWB + "('fromB')"); await B.evaluate("__sim.ws.getBlockById('fromB').moveBy(0,60)"); await A.wait_for_timeout(900)
                chk('a block added on each device shows on the other', await A.evaluate("!!__sim.ws.getBlockById('fromB')") and await B.evaluate("!!__sim.ws.getBlockById('fromA')"))
                await B.evaluate("__sim.ws.getBlockById('fromA').setFieldValue('42','NUM')"); await A.wait_for_timeout(800)
                chk('a changed number shows on the other device', (await A.evaluate("__sim.ws.getBlockById('fromA').getFieldValue('NUM')")) == '42')
                await A.evaluate("__sim.ws.getBlockById('fromB').dispose()"); await A.wait_for_timeout(3000)
                chk('after add / change / delete both devices hold the same program', (await X(A)) == (await X(B)) and not await B.evaluate("!!__sim.ws.getBlockById('fromB')"))
                await A.evaluate("__sim.ws.getBlockById('fromA').select()"); await B.wait_for_timeout(900)
                chk('guest sees the owner\'s name on the block the owner holds', (await B.evaluate("[...document.querySelectorAll('.rtag')].map(t=>t.textContent).join()")) == 'Lior')
                # own-program tab by tap
                shared = await X(B); await B.tap('#tabMine'); await B.wait_for_timeout(600)
                chk('My program tab: own program, not the shared one', (await X(B)) != shared and (await B.evaluate("__sim.roomInfo().away")))
                await B.tap('#tabRoom'); await B.wait_for_timeout(1200)
                chk('Shared room tab: back on the shared program', (await X(B)) == (await X(A)))
                # shared run: the phone jumps to the Robot view
                await A.evaluate("__sim.setSim(20)"); await B.evaluate("__sim.setSim(20)")
                await A.click('#bStart'); await B.wait_for_timeout(600)
                chk('Start on one device runs the robot on the other', 'Lior pressed Start' in await B.inner_text('#log'))
                if await phone(B): chk('phone: jumps to the Robot view to watch the shared run', (await B.evaluate("document.body.dataset.mv")) == 'robot' and (await B.evaluate("document.querySelector('#view canvas').getBoundingClientRect().width")) > 200)
                await B.screenshot(path=f'{OUT}/{tag}_B3_run.png')
                await A.wait_for_function("document.getElementById('bStop').disabled", timeout=30000); await B.wait_for_function("document.getElementById('bStop').disabled", timeout=30000); await A.wait_for_timeout(900)
                chk('after the run robot and cubes match on both devices', (await A.evaluate("JSON.stringify(__sim.sceneState())")) == (await B.evaluate("JSON.stringify(__sim.sceneState())")))
                # a cube added on one device appears on the other
                if await phone(A): await A.tap('#mtabs button[data-v=robot]'); await A.wait_for_timeout(300)
                c0 = await B.evaluate("__sim.cubes().length"); await A.tap('#bAddCube'); await B.wait_for_timeout(1200)
                chk('a cube added on one device appears on the other', (await B.evaluate("__sim.cubes().length")) == c0 + 1)
                # leave
                if await phone(B): await B.tap('#mtabs button[data-v=blocks]'); await B.wait_for_timeout(300)
                await B.tap('#roomLeave'); await B.wait_for_timeout(900)
                chk('guest leaves by tap: room bar gone, owner sees 1', not await vB('#roomBar') and (await A.inner_text('#eyeN')) == '1')
                await A.evaluate("__sim.ws.getBlockById('fromA').setFieldValue('7','NUM')"); await B.wait_for_timeout(700)
                chk('after leaving, room changes do not reach the guest', not await B.evaluate("!!__sim.ws.getBlockById('fromA')"))
                chk('no JS errors', not errs, errs)
                ok(f'{da} ({DEV[da][0]}x{DEV[da][1]}) with {db} ({DEV[db][0]}x{DEV[db][1]}): working together works', not fails, fails)
                await br.close()
    finally:
        srv.terminate()
    print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
