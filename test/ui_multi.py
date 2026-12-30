from playwright.sync_api import sync_playwright
import os
from pathlib import Path
import re
import tempfile
url = os.environ["SORIGYEOL_URL"]
assert re.fullmatch(r'http://127[.]0[.]0[.]1:[0-9]+/',url)
inputs = [Path(os.environ['SORIGYEOL_TEST_SAMPLE'+str(i)]) for i in range(3)]
assert len({s.name for s in inputs})==3
temp = tempfile.TemporaryDirectory()
qa = Path(temp.name)
import wave
def check(page):
    def pick(ids):
        page.set_input_files('#file',[str(inputs[i]) for i in ids])
    def shot(n):
        page.screenshot(path=str(qa/f'{n}.png'),full_page=True)
    def waitok():
        page.wait_for_selector('#work',state='hidden',timeout=160000)
        print(page.inner_text('#message'))
        assert not page.is_visible('#message.error')
    def register():
        page.check('#consent')
        page.click('#register')
        page.wait_for_selector('#libraryPane',timeout=120000)
        waitok()
    page.goto(url)
    page.wait_for_selector('#newPane')
    assert page.inner_text('#count')=='0', 'Use a clean test home'
    pick([0,1,1])
    page.wait_for_selector('#clip')
    assert page.locator('#queue button').count()==2
    assert '이미 목록' in page.inner_text('#message')
    page.click('#queue button:nth-child(2)')
    page.locator('#filename').filter(has_text=inputs[1].name).wait_for()
    page.locator('#duration').press('Home')
    page.locator('#start').press('End')
    page.click('#queue button:first-child')
    page.locator('#filename').filter(has_text=inputs[0].name).wait_for()
    page.click('#queue button:nth-child(2)')
    page.locator('#filename').filter(has_text=inputs[1].name).wait_for()
    assert page.input_value('#duration')=='3'
    page.locator('#duration').press('End')
    page.fill('#name','테스트 목소리')
    page.check('#consent')
    page.click('#preview')
    shot('two')
    page.set_viewport_size({'width':375,'height':800})
    shot('mobile')
    print('mobile width',page.evaluate('document.body.scrollWidth'))
    page.set_viewport_size({'width':1280,'height':900})
    register()
    print(page.inner_text('#voices'))
    assert '녹음 2개' in page.inner_text('#voices')
    page.click('#append')
    pick([0,2])
    page.wait_for_selector('#clip')
    register()
    print(page.inner_text('#voices'))
    assert '녹음 3개' in page.inner_text('#voices')
    assert page.locator('#reference option').count()==4
    page.click('#example')
    for option in ['', '0']:
        page.select_option('#reference',option)
        page.click('#speak')
        page.wait_for_selector('#work',timeout=10000)
        waitok()
        assert page.input_value('#reference')==option
        with page.expect_download() as di: page.click('#download')
        path=qa/('ui'+(option or 'mix')+'.wav')
        di.value.save_as(str(path))
        with wave.open(str(path)) as f:
            print(f.getparams())
            assert f.getframerate()==24000 and f.getnframes()>12000
        shot('result'+option)
    page.reload()
    page.wait_for_selector('#append')
    assert '녹음 3개' in page.inner_text('#voices')
    page.click('#append')
    pick([0,1])
    page.wait_for_selector('#clip')
    page.click('#clear')
    page.wait_for_selector('#clip')
    page.check('#consent')
    page.click('#register')
    page.wait_for_selector('#message.error',timeout=50000)
    assert '모두 등록' in page.inner_text('#message')
    print('all duplicates rejected')
    page.click('#libraryTab')
    page.once('dialog',lambda d:d.accept())
    page.click('button[aria-label="테스트 목소리 삭제"]')
    page.wait_for_selector('#newPane')
    assert page.inner_text('#count')=='0'
with sync_playwright() as w:
    b=w.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox'])
    page=b.new_page(viewport={"width":1280,"height":900})
    page.set_default_timeout(10000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        check(page)
    finally:
        print('errors',errors)
        page.screenshot(path=str(qa/'end.png'),full_page=True)
        b.close()
    assert not errors
