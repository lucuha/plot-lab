"""Run with Playwright: CHROMIUM=/path/to/chromium python tests/browser_smoke.py."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


ROOT = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=ROOT))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
cases = [
    ("histogram", "値\n1\n2\n3\nbad\n", "utf-8", "#svgBtn", "2件"),
    ("scatter-matrix", '"気温,℃",湿度\n1,5\n2,,2\n3,4\n4,\n', "cp932", "#pngBtn", "2行"),
    ("violin", "分類\t得点\n北\t11\n北\t12\n西\t13\n2\t\n", "utf-8", "#svgBtn", "1行"),
]
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"), args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 320, "height": 780})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: errors.append(req.url) if not req.url.startswith(base) else None)
        for name, data, codec, export, skipped in cases:
            page.goto(base)
            assert page.evaluate("document.documentElement.scrollWidth") == 320
            page.locator(f'a[href="{name}.html"]').click()
            page.wait_for_url(base + name + ".html")
            def parse(line):
                return page.evaluate("l => PlotInput.fields(l, PlotInput.delimiter(l))", line)
            assert parse("1  2  3") == ["1", "2", "3"]
            assert parse("1; 2;3") == ["1", "2", "3"]
            assert parse('1,"unfinished') == []
            assert parse('1,"2"3') == []
            assert parse('"A, ""B""", 2') == ['A, "B"', '2']
            textarea = page.locator("#dataInput")
            sample = textarea.input_value()
            expect(page.locator("#chart")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth") == 320
            with page.expect_file_chooser() as chosen:
                page.locator("#openFile").click()
            file = {"name": "table.csv", "mimeType": "text/csv", "buffer": data.encode(codec)}
            chosen.value.set_files(file)
            expect(textarea).to_have_value(data)
            expect(page.locator("#inputStatus")).to_contain_text("UTF-8" if codec == "utf-8" else "Shift_JIS")
            expect(page.locator("#inputStatus")).to_contain_text("table.csv")
            expect(page.locator("#warningBox")).to_contain_text(skipped)
            if name == "scatter-matrix":
                expect(page.locator("#varList")).to_contain_text("気温,℃")
                expect(page.locator("#statsGrid .v")).to_have_text(["2", "2", "4", "2"])
            elif name == "violin":
                expect(page.locator("#varList label")).to_have_count(2)
                expect(page.locator("#statsGrid")).to_contain_text("北 (n=2)")
            else:
                expect(page.locator("#statsGrid .v").first).to_have_text("3")
            page.locator('a[href="#graph"]').click()
            expect(page.locator("#graph")).to_be_in_viewport()
            page.locator('a[href="#input"]').click()
            with page.expect_download() as result:
                page.locator(export).click()
            assert result.value.path().stat().st_size > 100
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.locator("#useExample").click()
            expect(textarea).to_have_value(data)
            expect(page.locator("#inputStatus")).to_contain_text("UTF-8" if codec == "utf-8" else "Shift_JIS")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator("#useExample").click()
            expect(textarea).to_have_value(sample)
            expect(page.locator("#warningBox")).to_be_hidden()
            page.locator("#fileInput").set_input_files({**file, "buffer": b"\x00\x00"})
            expect(page.locator("#inputStatus")).to_contain_text("読み込めません")
            expect(textarea).to_have_value(sample)
            # A rejected drop must not replace the editor or discard a valid chart.
            page.locator("#inputStatus").evaluate("el => el.textContent = ''")
            textarea.evaluate("""el => {
              const dt = new DataTransfer();
              dt.items.add(new File([""], "empty.txt"));
              el.dispatchEvent(new DragEvent("drop", {dataTransfer:dt, cancelable:true}));
            }""")
            expect(page.locator("#inputStatus")).to_contain_text("読み込めません")
            expect(textarea).to_have_value(sample)
            expect(page.locator(export)).to_be_enabled()
            for width in [390, 768, 1200]:
                page.set_viewport_size({"width": width, "height": 800})
                assert page.evaluate("document.documentElement.scrollWidth") == width
            page.set_viewport_size({"width": 320, "height": 780})
        assert not errors, errors
        browser.close()
finally:
    server.shutdown()
print("PASS: plot-lab browser smoke")
