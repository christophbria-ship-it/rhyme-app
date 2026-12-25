"""Candidate-only test; baseline deliberately fails the post-render read check. Not part of the production suite."""
from playwright.sync_api import expect


def test_phone_top_query_persistence_avoids_layout_capture_and_preserves_scroll_p307(browser,site_url):
    with browser.new_context(viewport={"width":360,"height":740},has_touch=True) as context:
        page=context.new_page()
        page.goto(site_url+"phone/?w=forget")
        expect(page.locator("#status strong")).to_have_text("forget",timeout=60000)
        page.wait_for_function("!!navigator.serviceWorker.controller")
        context.set_offline(True)
        page.evaluate("""()=>{
          window.scrollTo({top:0,behavior:"instant"});
          const desc=Object.getOwnPropertyDescriptor(window,"scrollY");
          if(!desc?.get||!desc.configurable)throw Error("scroll fixture unavailable");
          window.positionCaptures=[];
          Object.defineProperty(window,"scrollY",{configurable:true,get(){
            const value=desc.get.call(window);
            const stack=String(new Error().stack);
            if(stack.includes("capturePosition"))positionCaptures.push({
              word:document.querySelector("#status strong")?.textContent,
              state:document.querySelector("#status").dataset.state,value});
            return value;
          }});
        }""")
        page.fill("#q","nation")
        page.press("#q","Enter")
        expect(page.locator("#status strong")).to_have_text("nation")
        page.wait_for_function("""()=>JSON.parse(deviceStore.getItem("phone-sound-sheet-1")).query==="nation" """)
        assert not page.evaluate("""()=>positionCaptures.filter(x=>x.word==="nation"&&x.state==="done")""")
        assert page.evaluate("""()=>JSON.parse(deviceStore.getItem("phone-sound-sheet-1")).y""")==0
        # Actual movement after a top-of-page query updates the saved position.
        y=page.evaluate("""()=>{
          const y=Math.min(600,document.scrollingElement.scrollHeight-innerHeight);
          scrollTo({top:y,behavior:"instant"});return y;
        }""")
        assert y>100
        page.wait_for_function("""y=>Math.abs(JSON.parse(deviceStore.getItem("phone-sound-sheet-1")).y-y)<2""",arg=y)
        # A same-query filter transition still captures the actual position.
        page.evaluate("()=>{positionCaptures.length=0;}")
        if not page.locator("#filters").evaluate("e=>e.open"):page.locator("#filters summary").tap()
        page.select_option("#sort","alpha")
        page.wait_for_function("""()=>JSON.parse(deviceStore.getItem("phone-sound-sheet-1")).filters.sort==="alpha" """)
        assert page.evaluate("""()=>positionCaptures.some(x=>x.word==="nation"&&x.state==="done")""")
        expect(page.locator("#status strong")).to_have_text("nation")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
