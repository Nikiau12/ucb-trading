// Run against the local Mini App in DEMO_MODE. The profile and initial signal
// feed are real local API responses; no third-party requests leave the browser.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');

const origin = new URL(process.env.UI_TEST_URL || 'http://127.0.0.1:8873').origin;
assert.ok(['127.0.0.1', 'localhost'].includes(new URL(origin).hostname));
const pairs = ['BTC', 'ETH', 'SOL', 'DOT', 'SUI'];

(async () => {
  const browser = await chromium.launch({headless: true, channel: 'chrome'});
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}});
    const errors = [], marketRequests = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) return route.abort();
      if (url.pathname.startsWith('/api/market/')) {
        marketRequests.push(url.pathname);
        return route.fulfill({json: []});
      }
      if (url.pathname.startsWith('/api/asset-icon/')) return route.fulfill({status: 404});
      return route.continue();
    });
    const me = page.waitForResponse(response => response.url() === origin + '/api/me');
    const feed = page.waitForResponse(response => response.url() === origin + '/api/signals');
    await page.goto(origin);
    const [meResponse, feedResponse] = await Promise.all([me, feed]);
    assert.equal(meResponse.status(), 200);
    assert.deepEqual((await meResponse.json()).signal_markets, pairs.map(pair => pair + '_USDT'));
    assert.equal(feedResponse.status(), 200);
    assert.ok((await feedResponse.json()).every(signal => pairs.includes(signal.symbol.split('_')[0])));

    await page.waitForFunction(count => document.querySelectorAll('.major-market-card').length === count, pairs.length);
    assert.deepEqual(await page.locator('.major-market-card strong').allTextContents(), pairs.map(pair => pair + ' / USDT'));
    await page.waitForFunction(() => document.querySelector('#chart-title').textContent === 'BITCOIN MARKET');
    await page.locator('#chart-error').waitFor();
    assert.ok(marketRequests.includes('/api/market/BTC_USDT'));
    assert.deepEqual(await page.locator('.bottom-nav button').evaluateAll(nodes=>nodes.map(b=>b.dataset.target)),
      ['overview','assistant','diary','settings']);
    assert.equal(await page.locator('#signal-archive').evaluate(el=>el.open),false);
    for (const width of [320, 390, 768]) {
      await page.setViewportSize({width, height: 844});
      for (const view of ['overview', 'settings']) {
        await page.locator(`[data-target=${view}]`).click();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      }
    }
    await page.locator('.signal-group-field summary').click();
    assert.deepEqual(await page.locator('#signal-group input').evaluateAll(nodes => nodes.map(n => n.dataset.groupId)),
      ['ALL', 'core_btc', 'core_eth', 'core_sol', 'l1']);
    assert.match(await page.locator('#signal-group label').last().textContent(), /DOT, SUI/);
    // Archive records, expired selections and chart failures must not turn into live plans.
    const quote = {time:Math.floor(Date.now()/1000),open:100,high:101,low:99,close:100,volume:2};
    const base = {side:'LONG',entry:100,stop:97,tp1:103,tp2:106,source:'scanner',
      created_at:new Date(Date.now()-19*3600000).toISOString(),tracking_status:'none'};
    const stale = ['TAO','ZEC','ASTER','XMR'].map((coin,i)=>({...base,id:i+1,symbol:coin+'_USDT',
      tracking_status:'active',trade_status:['stopped','expired','tp2_reached','cancelled_before_entry'][i]}));
    const live = {...base,id:10,symbol:'ETH_USDT',trade_status:'active'};
    let rows = [...stale, {...base,id:8,symbol:'BTC_USDT',trade_status:'untracked'},live];
    let chartDown=false, feedDown=false;
    const account={...await meResponse.json(),deposit:123,language:'ru',signal_direction_pilot:true,
      bingx_account:{connected:true,balance:123,checked_at:new Date().toISOString()}};
    await page.route('**/api/me',r=>r.fulfill({json:account}));
    await page.route('**/api/settings',r=>{
      account.signal_preferences=r.request().postDataJSON().signal_preferences;
      return r.fulfill({json:account});
    });
    await page.route('**/api/signals*',r=>feedDown?r.fulfill({status:503,json:{}}):r.fulfill({json:rows}));
    await page.route('**/api/market/**',r=>chartDown?r.fulfill({status:502,json:{}}):r.fulfill({json:[quote]}));
    await require('./miniapp_browser.cjs').localChart(page);
    await page.goto(origin);
    await page.waitForFunction(()=>overviewChart?.key==='ETH_USDT:4h:latest');
    assert.equal(await page.locator('#plan-symbol').textContent(),'ETH / USDT');
    assert.equal(await page.locator('.major-market-card.active-setup').count(),1);
    assert.doesNotMatch(await page.locator('#overview-view').innerText(),/TAO|ZEC|ASTER|XMR/);
    await page.click('[data-target=settings]');
    assert.equal(await page.locator('#signal-preferences-panel').isVisible(),true);
    await page.click('#signal-preferences-panel summary');
    await page.check('#signal-preferences-form [name=long][value=BTC_USDT]');
    await page.click('#signal-preferences-form [type=submit]');
    await page.waitForFunction(()=>document.querySelector('#signal-preferences-form').getAttribute('aria-busy')==='false');
    assert.deepEqual(account.signal_preferences,{long:['BTC_USDT'],short:[]});
    assert.equal(await page.locator('#signal-history').isVisible(),false);
    await page.click('[data-target=overview]');
    await page.click('.major-market-card.active-setup');
    rows=[...stale];
    chartDown=true;
    await page.evaluate(()=>refreshLiveData());
    assert.equal(await page.locator('#plan-body').isVisible(),false);
    assert.equal(await page.locator('#chart').isVisible(),false);
    assert.equal(await page.locator('#chart-price').textContent(),'—');
    assert.match(await page.locator('#chart-error').textContent(),/BingX/);
    assert.equal(await page.locator('#account-balance').textContent(),'123,00');
    chartDown=false;
    rows=[live];
    await page.evaluate(()=>refreshLiveData());
    assert.equal(await page.locator('#chart').isVisible(),true);
    assert.equal(await page.locator('#plan-symbol').textContent(),'ETH / USDT');
    feedDown=true;
    await page.evaluate(()=>refreshLiveData());
    assert.equal(await page.locator('#plan-body').isVisible(),false);
    assert.match(await page.locator('#plan-empty').innerText(),/временно недоступны/);
    assert.equal(await page.locator('#account-balance').textContent(),'123,00');
    feedDown=false;
    rows=stale;
    await page.goto(origin+'/?signal_id=4');
    await page.waitForFunction(()=>overviewChart?.key==='XMR_USDT:4h:latest');
    assert.equal(await page.locator('#plan-body.archived').isVisible(),true);
    assert.equal(await page.locator('#tracking-panel').isVisible(),false);
    assert.equal(await page.locator('#plan-numbers').isVisible(),false);
    assert.equal(await page.evaluate(()=>overviewChart.levels.length),0);
    await page.click('[data-target=overview]');
    await page.waitForFunction(()=>overviewChart?.key==='BTC_USDT:4h:latest');
    assert.equal(await page.locator('#plan-body').isVisible(),false);
    rows=[live];
    await page.goto(origin+'/?no_setup=SOL_USDT');
    await page.waitForFunction(()=>overviewChart?.key==='SOL_USDT:4h:latest');
    assert.equal(await page.locator('#plan-body').isVisible(),false);
    assert.match(await page.locator('#plan-empty').innerText(),/SOL/);
    assert.deepEqual(errors, []);
    console.log('Mini App: real demo API → five markets, four selectable groups, BTC default; widths 320/390/768.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
