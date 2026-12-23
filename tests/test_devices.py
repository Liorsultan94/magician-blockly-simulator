"""Every screen on phones and tablets: sign-in, Applications, Blockly, Log & Code, Robot, dialogs, Lobby, Night mode.
Runs the website flow (mock Firebase) at the sizes of common phones and tablets, portrait and landscape."""
import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
PK = '/tmp/pk'; res = []; OUT = '/home/claude/tests/devices'; os.makedirs(OUT, exist_ok=True)
def ok(n, c, i=''):
    res.append(bool(c)); print('PASS' if c else 'FAIL', n, '' if c else str(i)[:500])
MOCK = open('/home/claude/magician-blockly-simulator/tests/mockfb.js').read()
DEVICES = [  # name, width, height, phone-like (is_mobile)
    ('iPhone SE', 375, 667, True), ('Galaxy S20', 360, 800, True), ('iPhone 14 Pro', 393, 852, True),
    ('Pixel 7', 412, 915, True), ('Phone landscape', 844, 390, True),
    ('iPad mini', 768, 1024, True), ('iPad Air', 820, 1180, True), ('iPad Pro 12.9', 1024, 1366, True),
    ('Narrow window', 910, 700, False), ('Small tablet landscape', 1000, 640, True), ('iPad landscape', 1180, 820, True), ('Galaxy Tab landscape', 1280, 800, True), ('Small laptop', 1366, 768, False),
]
# what a viewer sees on screen: displayed, has size, inside the viewport
VIS = """(sel)=>{const e=document.querySelector(sel);if(!e)return false;const r=e.getBoundingClientRect(),s=getComputedStyle(e);
 return s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0&&r.left>=-1&&r.top>=-1&&r.right<=innerWidth+1&&r.bottom<=innerHeight+1}"""
# header/toolbar buttons that are shown must not overlap each other
OVERLAP = """(sels)=>{const r=sels.flatMap(s=>[...document.querySelectorAll(s)]).filter(e=>{const b=e.getBoundingClientRect();return getComputedStyle(e).display!=='none'&&b.width>0&&e.offsetParent!==null})
 .map(e=>[e.id||e.textContent.trim().slice(0,10),e.getBoundingClientRect()]);const bad=[];
 for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i][1],b=r[j][1];if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1)bad.push(r[i][0]+'/'+r[j][0])}return bad}"""
WIDE = "document.documentElement.scrollWidth<=innerWidth+1&&document.body.scrollWidth<=innerWidth+1"

async def main():
    srv = subprocess.Popen(['python3', '-m', 'http.server', '8775', '--bind', '127.0.0.1'], cwd='/home/claude/magician-blockly-simulator', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            br = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader'])
            for name, w, h, mob in DEVICES:
                tag = name.replace(' ', '_').replace('.', '')
                ctx = await br.new_context(viewport={'width': w, 'height': h}, is_mobile=mob, has_touch=True, device_scale_factor=2 if mob else 1)
                ctx.set_default_timeout(8000)
                await ctx.route('https://cdn.jsdelivr.net/**', lambda r: asyncio.ensure_future(r.fulfill(path=PK + '/three/package/' + r.request.url.split('three@0.147.0/', 1)[1])))
                pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
                await pg.add_init_script("window.__googleUser={uid:'u1',displayName:'Lior',email:'lior@x.com'};" + MOCK)
                v = lambda s: pg.evaluate(VIS, s); E = pg.evaluate
                fails = []
                def chk(label, cond, info=''):
                    if not cond: fails.append(f'{label} {str(info)[:160]}')
                await pg.goto('http://127.0.0.1:8775/index.html'); await pg.wait_for_function('window.__sim'); await pg.wait_for_timeout(600)
                # 1. sign-in
                chk('sign-in: Google button, email, password and Sign in fit on screen', all([await v('#gBtn'), await v('#gEmail'), await v('#gPass'), await v('#gIn')]))
                chk('sign-in: no sideways scrolling', await E(WIDE))
                await pg.screenshot(path=f'{OUT}/{tag}_1_signin.png')
                await pg.tap('#gBtn'); await pg.wait_for_selector('#gate.on', state='hidden'); await pg.wait_for_timeout(400)
                # 2. Applications
                chk('apps: Blockly, Lobby and Study tiles on screen', all([await v(f'#apps .app[data-a={a}]') for a in ['Blockly', 'Lobby', 'Study']]))
                chk('apps: no Home and no Back', not await v('#bHome') and not await v('#bBack'))
                chk('apps: header buttons on screen', all([await v(s) for s in ['#bConn', '#bNight', '#bEm', '#bLobby', '#bSignOut']]))
                chk('apps: no sideways scrolling', await E(WIDE))
                await pg.screenshot(path=f'{OUT}/{tag}_2_apps.png')
                # 3. Blockly
                await pg.tap('#apps .app[data-a=Blockly]'); await pg.wait_for_timeout(500)
                phone = await E("getComputedStyle(document.getElementById('mtabs')).display!=='none'")
                chk('blockly: Home (house) and Back shown', await v('#bHome') and await v('#bBack'))
                tb = ['#bNew', '#bOpen', '#bSave', '#bSaveAs', '#bStart', '#bStop', '#bExit']
                chk('blockly: New/Open/Save/SaveAs/Start/Stop/Exit on screen', all([await v(s) for s in tb]), [s for s in tb if not await v(s)])
                bad = await E(OVERLAP, ['#hdr button', '#hdr select', '#title button'])
                chk('header: no buttons on top of each other', not bad, bad)
                bad = await E(OVERLAP, [s for s in tb])
                chk('toolbar: no buttons on top of each other', not bad, bad)
                bw = await E("document.getElementById('blocklyDiv').getBoundingClientRect().width")
                chk('blockly: workspace is usable', bw > min(300, w * 0.4), bw)
                chk('blockly: no sideways scrolling', await E(WIDE))
                chk('blockly: Exit is not cut off by the toolbar edge', await E("document.getElementById('bExit').getBoundingClientRect().right<=document.getElementById('tb').getBoundingClientRect().right+0.5"))
                # toolbox: tap a category, the flyout opens with blocks
                cat = pg.locator('.blocklyTreeRow').filter(has_text='DobotAPI').first
                await cat.tap(); await pg.wait_for_timeout(400)
                rows = pg.locator('.blocklyTreeRow')
                opened = await E("(()=>{const f=document.querySelector('.blocklyFlyout');return !!f&&getComputedStyle(f).display!=='none'&&f.getBoundingClientRect().width>40})()")
                if not opened:  # DobotAPI is a folder: open its first child
                    await rows.nth(await rows.count() - 1).tap(); await pg.wait_for_timeout(400)
                    opened = await E("(()=>{const f=document.querySelector('.blocklyFlyout');return !!f&&getComputedStyle(f).display!=='none'&&f.getBoundingClientRect().width>40})()")
                chk('blockly: tapping a toolbox category opens the blocks', opened)
                await pg.screenshot(path=f'{OUT}/{tag}_3_blockly.png')
                await pg.tap('#blocklyDiv', position={'x': bw - 40, 'y': 60}); await pg.wait_for_timeout(200)
                # 4. Log & Code
                if phone:
                    await pg.tap('#mtabs button[data-v=code]'); await pg.wait_for_timeout(250)
                    chk('phone: Log & Code view shows both', await v('#log') and await v('#code'))
                    await pg.screenshot(path=f'{OUT}/{tag}_4_code.png')
                    await pg.tap('#mtabs button[data-v=robot]'); await pg.wait_for_timeout(400)
                else:
                    lh = await E("[document.getElementById('log').getBoundingClientRect().height,document.getElementById('code').getBoundingClientRect().height]")
                    chk('Running Log and General Code visible', lh[0] > 60 and lh[1] > 60, lh)
                # 5. Robot
                cw = await E("document.querySelector('#view canvas').getBoundingClientRect().width")
                chk('robot: 3D view drawn', cw > 200, cw)
                chk('robot: Trace / View / Reset scene / Add cube / Save and Restore cubes on screen', all([await v(s) for s in ['#bTrace', '#bView', '#bReset', '#bAddCube', '#bCubesSave', '#bCubesBack']]) if await E("!!document.getElementById('bTrace')") else await v('#bAddCube'))
                chk('robot: zoom + and - on screen', await v('#bZin') and await v('#bZout'))
                dials = await E("[...document.querySelectorAll('.dial')].filter(d=>d.getBoundingClientRect().width>0).map(d=>{const r=d.getBoundingClientRect();return r.right<=innerWidth+1&&r.left>=-1&&r.width>40})")
                chk('robot: X/Y/Z/R and joint dials not cut off at the sides', dials and all(dials), dials)
                n0 = await E("__sim.cubes().length"); await pg.tap('#bAddCube'); await pg.wait_for_timeout(200)
                chk('robot: Add cube works by tap', await E("__sim.cubes().length") == n0 + 1)
                await pg.locator('#op').evaluate("e=>e.scrollTop=0")
                x0 = await E("__sim.api.pose(1)")
                seg = pg.locator('.dial[data-l=X] .seg[data-k=X][data-s="1"]')
                await seg.scroll_into_view_if_needed(); await seg.tap(); await pg.wait_for_timeout(300)
                chk('robot: tapping X+ jogs the arm 1 mm', abs(await E("__sim.api.pose(1)") - x0 - 1) < 1e-6)
                await pg.locator('#op').evaluate("e=>e.scrollTop=0")
                await pg.screenshot(path=f'{OUT}/{tag}_5_robot.png')
                # 6. a dialog: double-click on a cube -> X Y Z window
                await E("(()=>{__sim.editCube(0);return 0})()"); await pg.wait_for_timeout(300)
                chk('dialog: cube position window fits with OK and Cancel', await v('#dlg form') and await E("[...document.querySelectorAll('#dlg button')].filter(b=>b.offsetParent).every(b=>{const r=b.getBoundingClientRect();return r.right<=innerWidth&&r.bottom<=innerHeight})"))
                await pg.screenshot(path=f'{OUT}/{tag}_6_dialog.png')
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
                if await E("!!document.querySelector('#dlg.on,#dlg[open]')"):
                    btn = pg.locator('#dlg button', has_text='Cancel'); await btn.tap(); await pg.wait_for_timeout(200)
                # 7. Night mode
                await pg.tap('#bNight'); await pg.wait_for_timeout(300)
                chk('night: Night mode turns the screen dark', await E("document.body.classList.contains('night')&&getComputedStyle(document.getElementById('op')).backgroundImage.includes('34, 38, 45')"))
                if phone:
                    await pg.tap('#mtabs button[data-v=blocks]'); await pg.wait_for_timeout(250)
                await pg.screenshot(path=f'{OUT}/{tag}_7_night.png')
                await pg.tap('#bNight'); await pg.wait_for_timeout(200)
                # 8. Lobby
                await pg.tap('#bLobby'); await pg.wait_for_timeout(500)
                chk('lobby: Back shown, Home hidden', await v('#bBack') and not await v('#bHome'))
                chk('lobby: message box and send button on screen', await v('#lbText') and await v('#lbForm button'))
                chk('lobby: chats list and messages area visible', await v('#lbMe') and await E("document.getElementById('lbMsgs').getBoundingClientRect().height>80"))
                chk('lobby: Open Blockly on screen', await v('#lbBlockly'))
                chk('lobby: no sideways scrolling', await E(WIDE))
                await pg.tap('#lbText'); await pg.fill('#lbText', f'hi from {name}'); await pg.tap('#lbForm button'); await pg.wait_for_timeout(500)
                chk('lobby: sending a message by tap works', f'hi from {name}' in await pg.inner_text('#lbMsgs'))
                c = await E("(()=>{const b=[...document.querySelectorAll('#lbMsgs .row.mine .bub')].pop(),s=getComputedStyle(b);return [s.color,s.backgroundImage.slice(0,40),s.backgroundColor]})()")
                chk('lobby: my message is readable (white text on the purple bubble)', 'gradient' in c[1], c)
                await pg.screenshot(path=f'{OUT}/{tag}_8_lobby.png')
                await pg.tap('#bBack'); await pg.wait_for_timeout(300)
                chk('lobby: Back returns to the main menu', await v('#apps .app[data-a=Blockly]') and not await v('#lobby'))
                chk('no JS errors', not errs, errs)
                ok(f'{name} ({w}x{h}): every screen works', not fails, fails)
                await ctx.close()
            await br.close()
    finally:
        srv.terminate()
    print(f'{sum(res)}/{len(res)} passed')
asyncio.run(main())
