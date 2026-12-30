"""Browser step of docs/untrue-replies-test-plan.md, section 5. Run it with docs/qa_browser.py."""
from qa_browser import *

WEB_PAGE = "<!DOCTYPE html><title>Sign in</title>"
UNKNOWN = ["Restart not confirmed",
           "The server's reply could not be read, so it is not known whether the game server was restarted.",
           "Check the server status on the Dashboard before you try again. Another restart disconnects anyone connected."]


@step("W4", "A double click on Restart Server, and the reply cannot be read")
def w4(b):
    b.seed()
    b.open("event")
    sent = []

    def spoiled(route):
        sent.append(route.request.method)
        route.fulfill(status=200, content_type="text/html", body=WEB_PAGE)
    b.page.route(f"{URL}/api/docker", spoiled)
    b.page.locator(".sidebar .restart-btn").dblclick()
    b.dialog().wait_for()
    b.page.wait_for_timeout(500)  # a second answer would open a second dialog
    b.t("one dialog, with the message", [1, UNKNOWN], [b.page.locator("dialog").count(), [x for x in b.texts() if x]])
    b.ok("one or two requests, as many as clicks at most", 1 <= len(sent) <= 2, len(sent))
    b.dialog().get_by_role("button", name="Close", exact=True).click()
    b.page.wait_for_timeout(500)  # the page takes the element away a moment after it has closed
    b.t("one click on Close leaves no dialog", 0, b.page.locator("dialog").count())
