"""Five-language mobile/desktop smoke test with synthetic accounts only."""
import os
import threading
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
import isolated as I

APP=I.boot(os.environ["EPI_HANDOFF"],question_build="2101")
I.seed(APP)
server=make_server("127.0.0.1",8798,APP,threaded=True)
threading.Thread(target=server.serve_forever,daemon=True).start()
count=0;bad=[]
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get("EPI_CHROMIUM") or None,args=["--no-sandbox"])
        for role in ("admin","reseller"):
            context=browser.new_context()
            page=context.new_page()
            page.goto("http://127.0.0.1:8798/"+role+"/login")
            if role=="reseller":page.fill("[name=username]","reseller-a")
            page.fill("[name=password]","test-admin-passwort" if role=="admin" else "passwort-A")
            # Exclude locale selector's own submit button.
            page.locator("main form:not(.locale-menu) button[type=submit]").first.click()
            assert page.url.endswith("/"+role)
            for width,height in ((360,740),(1440,900)):
                page.set_viewport_size({"width":width,"height":height})
                for language in ("de","en","it","tr","pl"):
                    selector=page.locator(".locale-menu:visible").first
                    selector.locator("select").select_option(language)
                    selector.locator("button").click()
                    assert page.locator("html").get_attribute("lang")==language
                    for route in ("","/support","/mitteilungen","/nachrichten" if role=="admin" else "/nachrichten/dialog"):
                        res=page.goto("http://127.0.0.1:8798/"+role+route)
                        count+=1
                        overflow=page.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
                        if res.status!=200 or overflow>1:bad.append((role,width,language,route,res.status,overflow))
            context.close()
        browser.close()
finally:server.shutdown()
print("Checked",count,"localized routes; overflow/status problems",bad)
assert not bad
