const {dirname,join}=require('node:path');

// Serve the same pinned build as the Mini App without contacting the CDN.
async function localChart(page){
  const file=join(dirname(require.resolve('lightweight-charts')),'dist','lightweight-charts.standalone.production.js');
  await page.route('https://unpkg.com/lightweight-charts@4.2.2/dist/lightweight-charts.standalone.production.js',
    route=>route.fulfill({path:file,headers:{'access-control-allow-origin':'*'}}));
}

async function openArchive(page){
  await page.click('[data-target=settings]');
  if(!await page.locator('#signal-archive').evaluate(el=>el.open)){
    await page.click('#signal-archive > summary');
  }
}

module.exports={localChart,openArchive};
