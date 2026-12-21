"""Check the bilingual, offline planner and local OCR at its real project subpath."""
from base64 import b64decode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import tempfile
import threading
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def read_photo(page):
    # A synthetic strip of printed hours exercises the actual local OCR worker.
    encoded = page.evaluate("""() => {
        const canvas = document.createElement('canvas');
        canvas.width = 410; canvas.height = 140;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = 'white'; ctx.fillRect(0,0,410,140);
        ctx.fillStyle = 'black'; ctx.font = 'bold 80px Arial'; ctx.fillText('9h-23h',40,100);
        return canvas.toDataURL().split(',')[1];
    }""")
    page.locator('#photo summary').click()
    page.locator('#lens input').set_input_files(
        {'name': 'synthetic-hours.png', 'mimeType': 'image/png', 'buffer': b64decode(encoded)})
    page.get_by_role('button', name='Read selected text').click()
    expect(page.locator('#reading')).to_have_value(re.compile(r'.+'),timeout=65000)
    assert '23' in page.locator('#reading').input_value()
    # A visitor can correct the text and must explicitly select a code and pole.
    page.locator('#reading').fill('9h–23h EXCEPTE S3R')
    page.locator('#suggest').click()
    page.locator('#suggestions button').first.click()
    assert page.locator('#place').input_value() == 'R-PF'
    assert page.locator('#choices button').count() == 10
    assert '58613' in page.locator('#pole-id').inner_text()
    page.locator('#more').click()
    assert page.locator('#choices button').count() == 20
    page.locator('#reset').click()


def exercise(page, base, screenshots):
    page.clock.set_fixed_time('2027-03-01T12:00:00Z')
    page.goto(base)
    page.wait_for_selector('#tool')
    assert page.locator('#name').inner_text() == 'Rue Prince-Arthur Ouest'
    assert '08:00' in page.locator('#result strong').inner_text()
    assert page.locator('#stack article').count() == 3
    assert page.locator('#bars .active').count() == 2
    assert page.locator('#alarm').is_hidden()
    assert 'Prince-Arthur' in page.locator('#namesake').get_attribute('href')
    assert 'network=bixi-montreal' in page.locator('a[href*="dockdiary"]').get_attribute('href')
    page.screenshot(path=str(screenshots / 'desktop.png'), full_page=True)
    page.locator('#confirmed').check()
    with page.expect_download() as dl:
        page.locator('#alarm').click()
    assert dl.value.suggested_filename == 'parkingtimeline.ics'
    text = dl.value.path().read_text()
    assert 'TRIGGER:-PT15M' in text and '58613' not in text
    page.locator('#temporary').check()
    assert page.locator('#alarm').is_hidden()
    assert 'Temporary' in page.locator('#result').inner_text()
    page.locator('#temporary').uncheck()
    page.locator('.side label').last.click()
    assert 'at arrival' in page.locator('#result strong').inner_text()
    page.locator('#panel-1 select').select_option('unknown')
    assert 'incomplete' in page.locator('#result').inner_text()
    page.locator('#examples button').nth(1).click()
    assert '08:00–08:50' in page.locator('#bars').inner_text()
    page.locator('#permit').check()
    assert '08:00' in page.locator('#result strong').inner_text()
    page.locator('#examples button').last.click()
    page.locator('#confirmed').check()
    assert page.locator('#alarm').is_hidden()
    assert page.locator('#bars .unknown').count() == 1
    page.locator('#examples button').first.click()
    read_photo(page)
    page.locator('#place').fill('<img onerror=alert(1)>')
    assert 'No match' in page.locator('#count').inner_text()
    page.locator('#place').fill('6220')
    page.locator('#choices button').first.click()
    assert page.locator('#when').input_value() == '2027-03-01T07:00'
    assert '6220' in page.locator('#pole-id').inner_text()
    page.locator('#nearby').select_option(index=1)
    assert '6220' not in page.locator('#pole-id').inner_text()
    page.locator('#duration').fill('1500')
    assert page.locator('#chart').is_hidden()
    page.locator('[data-min="120"]').click()
    assert page.locator('#chart').is_visible()
    page.locator('#examples button').first.click()
    page.emulate_media(media='print')
    assert page.locator('#coverage').is_visible() and page.locator('#bars').is_visible()
    page.emulate_media(media='screen')
    page.set_viewport_size({'width':390,'height':844})
    page.locator('#language').click()
    page.wait_for_selector('#tool')
    assert page.locator('html').get_attribute('lang') == 'fr-CA'
    assert 'Première restriction à 08:00' in page.locator('#result strong').inner_text()
    assert page.locator('#place').bounding_box()['y'] < 844
    page.screenshot(path=str(screenshots / 'mobile.png'), full_page=True)
    page.locator('.side label').last.click()
    assert 'dès l’arrivée' in page.locator('#result').inner_text()
    page.locator('#place').fill('Prince Arthur')
    assert page.locator('#choices button').count() > 0
    page.set_viewport_size({'width':320,'height':700})
    assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    page.goto(base + '?pole=58613&edition=1900-01-01')
    page.wait_for_selector('#tool')
    assert 'edition unavailable' in page.locator('#status').inner_text()
    assert page.locator('#when').input_value() == '2027-03-01T07:00'
    page.route('**/editions/*.json',lambda route: route.fulfill(status=503))
    page.goto(base)
    expect(page.locator('#status')).to_contain_text('could not be read')
    assert page.locator('#tool').is_hidden()


def main():
    screenshots = ROOT / 'browser-checks'
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(ROOT / 'dist', Path(tmp) / 'parkingtimeline')
        server = ThreadingHTTPServer(('127.0.0.1', 0),partial(QuietHandler,directory=tmp))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={'width':1280,'height':1000},timezone_id='Asia/Tokyo')
                errors = []
                requests = []
                page.on('pageerror',lambda error: errors.append(str(error)))
                page.on('request',lambda request: requests.append((request.method,request.url)))
                origin = f'http://127.0.0.1:{server.server_port}/'
                exercise(page,origin+'parkingtimeline/',screenshots)
                assert not errors, errors
                assert all(method=='GET' and url.startswith((origin,'blob:','data:')) for method,url in requests)
                assert all('synthetic-hours' not in url and 'EXCEPTE' not in url for _,url in requests)
                browser.close()
            print('Chromium passed. Both languages, arrows, overnight, OCR, alerts, fallback, print and mobile layouts.')
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    main()
